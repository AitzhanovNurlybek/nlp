"""Text normalisation shared by every model, the notebook and the demo.

clean_text is the same function as in the notebook: lower-case, keep Russian
and the nine Kazakh-specific letters, digits and basic punctuation, collapse
whitespace. Dropping the Kazakh letters here would silently corrupt every
Kazakh complaint, so they are part of the allowed alphabet.
"""
import re

KK_EXTRA = "әғқңөұүһі"
_NOT_ALLOWED = re.compile("[^а-яё" + KK_EXTRA + "0-9\\s.,]")
_SPACES = re.compile("\\s+")


def clean_text(text) -> str:
    text = str(text).lower()
    text = _NOT_ALLOWED.sub(" ", text)
    return _SPACES.sub(" ", text).strip()
