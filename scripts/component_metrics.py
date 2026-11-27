"""Collect the component numbers measured in the executed notebook.

    jupyter nbconvert --to notebook --execute --inplace triage_project.ipynb
    python scripts/component_metrics.py

Language identification, the fact layer against the gold standard, the danger
phrases on their own, and robustness to typos are measured in
triage_project.ipynb. This script reads those printed tables from the
notebook's outputs into results/components.json, so the slides and the report
quote them without retyping. It fails loudly if a table is missing or changed
shape, instead of writing a wrong number.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
nb = json.loads((ROOT / "triage_project.ipynb").read_text(encoding="utf-8"))
code = [c for c in nb["cells"] if c["cell_type"] == "code"]
assert all(c.get("execution_count") == i + 1 for i, c in enumerate(code)), "run the notebook top to bottom first"


def output_of(marker):
    for c in code:
        if marker in "".join(c["source"]):
            return "\n".join("".join(o.get("text", "")) or "".join(o.get("data", {}).get("text/plain", ""))
                             for o in c.get("outputs", []))
    raise SystemExit(f"cell with {marker!r} not found")


def floats(pattern, text, n):
    m = re.search(pattern, text)
    if not m:
        raise SystemExit(f"pattern not found: {pattern}")
    vals = [float(x) for x in m.groups()]
    assert len(vals) == n
    return vals


out = {}

t = output_of("learned detector, validation")
acc, kk, mixed, ru = floats(r"learned\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)", t, 4)
r_acc, r_kk, r_mixed, r_ru = floats(r"rule\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)", t, 4)
out["language_id_validation"] = {"learned": {"accuracy": acc, "recall_kk": kk, "recall_mixed": mixed, "recall_ru": ru},
                                 "rule": {"accuracy": r_acc, "recall_kk": r_kk, "recall_mixed": r_mixed, "recall_ru": r_ru}}

t = output_of("NER measured against the gold standard")
tp, fp, fn, p, r, f = floats(r"symptoms\s+(\d+)\s+(\d+)\s+(\d+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)", t, 6)
ltp, lfp, lfn, lp, lr, lf = floats(r"locations\s+(\d+)\s+(\d+)\s+(\d+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)", t, 6)
out["ner_gold"] = {"n": 60, "symptoms": {"tp": tp, "fp": fp, "fn": fn, "precision": p, "recall": r, "f1": f},
                   "locations": {"tp": ltp, "fp": lfp, "fn": lfn, "precision": lp, "recall": lr, "f1": lf}}

t = output_of("def flag_stats")
n, caught, rec, prec = floats(r"validation \(all\)\s+(\d+)\s+(\d+)\s+([\d.]+)\s+([\d.]+)", t, 4)
out["danger_phrases_validation"] = {"emergencies": n, "caught": caught, "recall": rec, "precision": prec}

t = output_of("EXTERNAL HOLDOUT WITH SYNTHETIC TYPOS")
rows = [[float(x) for x in m] for m in re.findall(r"\b(?:off|on)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)", t)]
assert len(rows) == 4, f"expected 4 rows (0%/30% x off/on), got {len(rows)}"
clean_off, _, off, on = rows
out["typos_external_30pct"] = {"clean": dict(zip(["urgency_f1", "emergency_recall", "doctor_f1"], clean_off)),
                               "no_repair": dict(zip(["urgency_f1", "emergency_recall", "doctor_f1"], off)),
                               "repair": dict(zip(["urgency_f1", "emergency_recall", "doctor_f1"], on))}
d0 = floats(r"without the new rules: found (\d+) of (\d+), extra (\d+)", t, 3)
d1 = floats(r"with the new rules: found (\d+) of (\d+), extra (\d+)", t, 3)
out["duration_gold"] = {"before": {"found": d0[0], "of": d0[1], "extra": d0[2]},
                        "after": {"found": d1[0], "of": d1[1], "extra": d1[2]}}

(ROOT / "results" / "components.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
print(json.dumps(out, indent=1))
