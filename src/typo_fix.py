"""Spelling repair before the dictionary-based layers (entities, danger phrases).

The classifiers read character n-grams and barely notice a typo; the entity
layer and the danger-phrase list match whole words, and one wrong letter makes
them blind ("сазнание", "атдает"). This module maps an unknown Russian word to
the most frequent known Russian word one edit away (two for words of 6+
letters: "галава" -> "голова").

Two guards, both learned the hard way:
  * Vocabulary comes from the TRAINING split only — nothing from evaluation.
  * Kazakh is never "corrected". Without this guard "танауым" (nose) became
    "тамағым" (throat) and changed the doctor. A word with a Kazakh-only
    letter, or any word seen in a Kazakh training complaint, is left
    alone, and corrections only ever land on Russian words.
"""
import re
from collections import Counter

RU = "абвгдеёжзийклмнопрстуфхцчшщъыьэюя"
KK_EXTRA = "әғқңөұүһі"
WORD_RE = re.compile(f"[{RU}{KK_EXTRA}]+")


def _edits1(w):
    splits = [(w[:i], w[i:]) for i in range(len(w) + 1)]
    deletes = [a + b[1:] for a, b in splits if b]
    swaps = [a + b[1] + b[0] + b[2:] for a, b in splits if len(b) > 1]
    replaces = [a + c + b[1:] for a, b in splits if b for c in RU]
    inserts = [a + c + b for a, b in splits for c in RU]
    return set(deletes + swaps + replaces + inserts)


class TypoFixer:
    def __init__(self, texts, langs, is_known_ru=None, min_count=2):
        ru, kk = Counter(), set()
        for t, lang in zip(texts, langs):
            words = WORD_RE.findall(str(t).lower())
            if lang == "kk":
                kk.update(words)
            else:  # Russian, and the Russian half of mixed complaints
                ru.update(w for w in words if not any(ch in KK_EXTRA for ch in w))
        self.vocab = {w: n for w, n in ru.items() if n >= min_count and w not in kk}
        self.protected = kk
        self.is_known_ru = is_known_ru or (lambda w: False)
        self._cache = {}

    def fix_word(self, w):
        if w in self._cache:
            return self._cache[w]
        out = w
        if (len(w) >= 4 and w not in self.vocab and w not in self.protected
                and not any(ch in KK_EXTRA for ch in w)
                and not self.is_known_ru(w)):
            e1 = _edits1(w)
            cand = [c for c in e1 if c in self.vocab]
            if not cand and len(w) >= 6:
                cand = [c2 for c in e1 for c2 in _edits1(c) if c2 in self.vocab]
            if cand:
                out = max(cand, key=self.vocab.get)
        self._cache[w] = out
        return out

    def fix(self, text):
        return WORD_RE.sub(lambda m: self.fix_word(m.group(0)), str(text).lower())
