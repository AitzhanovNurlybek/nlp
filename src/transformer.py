"""Proposed model: a pretrained multilingual Transformer, fine-tuned end to end.

Encoder   intfloat/multilingual-e5-small — 12 Transformer layers, hidden size
          384, 12 attention heads; XLM-RoBERTa SentencePiece tokenizer with a
          250k-token vocabulary that covers Russian and Kazakh.
Input     "query: " + raw complaint -> token IDs, truncated to max_length,
          padded per batch to the longest sequence; the attention mask marks
          real tokens (1) vs padding (0).
Pooling   mean of the last hidden states over real tokens (the attention mask).
Head      dropout -> Linear(384, n_classes) -> logits; softmax gives confidence.
Loss      cross-entropy with balanced class weights.
Training  AdamW, linear warm-up then linear decay, gradient clipping 1.0, all
          weights trainable; after every epoch validation loss and macro F1 are
          measured; the checkpoint with the best validation macro F1 is kept and
          training stops early when it has not improved for `patience` epochs.
"""
import json
import math
import random
import time
from pathlib import Path

import numpy as np
import torch
from sklearn.metrics import f1_score
from torch import nn
from transformers import AutoModel, AutoTokenizer, get_linear_schedule_with_warmup

PREFIX = "query: "


def set_seed(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


class Classifier(nn.Module):
    def __init__(self, encoder_name, n_classes, dropout=0.1, freeze_embeddings=False):
        super().__init__()
        self.encoder = AutoModel.from_pretrained(encoder_name)
        if freeze_embeddings:
            # the 250k x 384 token-embedding matrix is ~80% of all weights; it is
            # kept as pretrained, and the 12 Transformer layers + head are trained
            for p in self.encoder.embeddings.parameters():
                p.requires_grad = False
        self.dropout = nn.Dropout(dropout)
        self.head = nn.Linear(self.encoder.config.hidden_size, n_classes)

    def forward(self, input_ids, attention_mask):
        hidden = self.encoder(input_ids=input_ids, attention_mask=attention_mask).last_hidden_state
        mask = attention_mask.unsqueeze(-1).float()
        pooled = (hidden * mask).sum(1) / mask.sum(1).clamp(min=1e-9)
        return self.head(self.dropout(pooled))


def batches(tokenizer, texts, labels, batch_size, max_length, shuffle, generator=None):
    """Length-bucketed batches: texts of similar length share a batch, so padding
    (to the longest text in the batch) stays small. Training order is still
    random: indices are shuffled, sorted by length only inside chunks of 50
    batches, and the resulting batches are shuffled again. Yields the indices
    too, so predictions can be put back in the original order."""
    n = len(texts)
    if shuffle:
        order = torch.randperm(n, generator=generator).tolist()
        chunk = batch_size * 50
        groups = []
        for i in range(0, n, chunk):
            part = sorted(order[i:i + chunk], key=lambda j: len(texts[j]))
            groups += [part[k:k + batch_size] for k in range(0, len(part), batch_size)]
        perm = torch.randperm(len(groups), generator=generator).tolist()
        groups = [groups[p] for p in perm]
    else:
        order = sorted(range(n), key=lambda j: len(texts[j]))
        groups = [order[k:k + batch_size] for k in range(0, n, batch_size)]
    for idx in groups:
        enc = tokenizer([PREFIX + texts[j] for j in idx], padding=True, truncation=True,
                        max_length=max_length, return_tensors="pt")
        y = torch.tensor([labels[j] for j in idx]) if labels is not None else None
        yield idx, enc["input_ids"], enc["attention_mask"], y


@torch.no_grad()
def predict_proba(model, tokenizer, texts, max_length, batch_size=64):
    model.eval()
    texts = list(texts)
    out = None
    for idx, ids, mask, _ in batches(tokenizer, texts, None, batch_size, max_length, False):
        p = torch.softmax(model(ids, mask), dim=-1).numpy()
        if out is None:
            out = np.zeros((len(texts), p.shape[1]), dtype=np.float32)
        out[idx] = p
    return out


@torch.no_grad()
def evaluate_loss(model, tokenizer, texts, y, loss_fn, max_length, batch_size=64):
    model.eval()
    total, preds = 0.0, np.zeros(len(texts), dtype=int)
    for idx, ids, mask, yb in batches(tokenizer, texts, y, batch_size, max_length, False):
        logits = model(ids, mask)
        total += loss_fn(logits, yb).item() * len(yb)
        preds[idx] = logits.argmax(-1).numpy()
    return total / len(texts), preds


def train(cfg, train_texts, train_y, val_texts, val_y, labels, out_dir: Path, log=print):
    """Fine-tune and keep the best-on-validation checkpoint. Returns the history."""
    set_seed(cfg["seed"])
    torch.set_num_threads(cfg.get("threads", torch.get_num_threads()))
    out_dir.mkdir(parents=True, exist_ok=True)
    tokenizer = AutoTokenizer.from_pretrained(cfg["encoder"])
    model = Classifier(cfg["encoder"], len(labels), cfg["dropout"], cfg.get("freeze_embeddings", False))

    counts = np.bincount(train_y, minlength=len(labels))
    weights = torch.tensor(len(train_y) / (len(labels) * np.maximum(counts, 1)), dtype=torch.float)
    loss_fn = nn.CrossEntropyLoss(weight=weights)

    no_decay = ["bias", "LayerNorm.weight", "layer_norm"]
    trainable = [(n, p) for n, p in model.named_parameters() if p.requires_grad]
    params = [
        {"params": [p for n, p in trainable if not any(k in n for k in no_decay)],
         "weight_decay": cfg["weight_decay"]},
        {"params": [p for n, p in trainable if any(k in n for k in no_decay)],
         "weight_decay": 0.0},
    ]
    optimizer = torch.optim.AdamW(params, lr=cfg["lr"])
    steps_per_epoch = math.ceil(len(train_texts) / cfg["batch_size"])
    total_steps = steps_per_epoch * cfg["max_epochs"]
    scheduler = get_linear_schedule_with_warmup(optimizer, int(cfg["warmup_ratio"] * total_steps),
                                                total_steps)

    history = {"step": [], "train_loss": [], "lr": [], "epoch": [], "epoch_train_loss": [],
               "val_loss": [], "val_macro_f1": [], "val_emergency_recall": [], "epoch_seconds": []}
    gen = torch.Generator().manual_seed(cfg["seed"])
    best, bad, step = -1.0, 0, 0
    t_start = time.time()
    for epoch in range(1, cfg["max_epochs"] + 1):
        model.train()
        t0, running, seen = time.time(), 0.0, 0
        for _, ids, mask, yb in batches(tokenizer, train_texts, train_y, cfg["batch_size"],
                                        cfg["max_length"], True, gen):
            loss = loss_fn(model(ids, mask), yb)
            optimizer.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            scheduler.step()
            step += 1
            running += loss.item() * len(yb)
            seen += len(yb)
            if step % cfg["log_every"] == 0:
                history["step"].append(step)
                history["train_loss"].append(running / seen)
                history["lr"].append(scheduler.get_last_lr()[0])
                log(f"epoch {epoch} step {step}/{total_steps} train_loss {running / seen:.4f}")
        val_loss, val_pred = evaluate_loss(model, tokenizer, val_texts, val_y, loss_fn, cfg["max_length"])
        f1 = f1_score(val_y, val_pred, average="macro")
        em = (float(((val_pred == labels.index("emergency")) & (np.asarray(val_y) == labels.index("emergency"))).sum()
                    / max((np.asarray(val_y) == labels.index("emergency")).sum(), 1))
              if "emergency" in labels else None)
        history["epoch"].append(epoch)
        history["epoch_train_loss"].append(running / seen)
        history["val_loss"].append(val_loss)
        history["val_macro_f1"].append(float(f1))
        history["val_emergency_recall"].append(em)
        history["epoch_seconds"].append(time.time() - t0)
        log(f"epoch {epoch}: train_loss {running / seen:.4f} val_loss {val_loss:.4f} "
            f"val_macro_f1 {f1:.4f} ({time.time() - t0:.0f}s)")
        if f1 > best:
            best, bad = f1, 0
            torch.save(model.state_dict(), out_dir / "model.pt")
            history["best_epoch"] = epoch
        else:
            bad += 1
            if bad >= cfg["patience"]:
                log(f"early stopping after epoch {epoch}")
                break
        (out_dir / "history.json").write_text(json.dumps(history, indent=1))

    history["train_seconds"] = time.time() - t_start
    history["best_val_macro_f1"] = best
    slim_checkpoint(out_dir, cfg)
    history["trainable_parameters"] = int(sum(p.numel() for p in model.parameters() if p.requires_grad))
    history["total_parameters"] = int(sum(p.numel() for p in model.parameters()))
    (out_dir / "history.json").write_text(json.dumps(history, indent=1))
    return history


SLIM = "model_trainable.pt"


def slim_checkpoint(out_dir: Path, cfg):
    """Write the checkpoint that goes into git: every trained weight, without the
    frozen token-embedding matrix (identical to the pretrained one, ~380 MB).
    ~86 MB instead of ~470 MB, and it restores the model exactly."""
    full = out_dir / "model.pt"
    if not full.exists():
        return
    state = torch.load(full, map_location="cpu")
    if cfg.get("freeze_embeddings"):
        state = {k: v for k, v in state.items() if not k.startswith("encoder.embeddings.")}
    torch.save(state, out_dir / SLIM)


def load(cfg, labels, ckpt: Path):
    """Load a fine-tuned model from checkpoints/<run>/ — the slim checkpoint when
    present (embeddings then come from the pretrained encoder), else model.pt."""
    ckpt = Path(ckpt)
    tokenizer = AutoTokenizer.from_pretrained(cfg["encoder"])
    model = Classifier(cfg["encoder"], len(labels), cfg["dropout"], cfg.get("freeze_embeddings", False))
    slim = ckpt.parent / SLIM if ckpt.name != SLIM else ckpt
    if slim.exists():
        missing, unexpected = model.load_state_dict(torch.load(slim, map_location="cpu"), strict=False)
        assert not unexpected and all(k.startswith("encoder.embeddings.") for k in missing), (missing, unexpected)
    else:
        model.load_state_dict(torch.load(ckpt, map_location="cpu"))
    model.eval()
    return model, tokenizer


def has_checkpoint(run_dir: Path):
    return (Path(run_dir) / SLIM).exists() or (Path(run_dir) / "model.pt").exists()
