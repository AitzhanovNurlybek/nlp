"""Baseline: TF-IDF on character 3-5 grams + a linear classifier.

Input representation: the cleaned text is cut into overlapping character
n-grams of length 3-5 inside word boundaries ("char_wb"); each n-gram is a
feature weighted by TF-IDF. No tokenizer, no padding — a complaint becomes one
sparse vector whose length is the vocabulary size.

urgency -> LogisticRegression (multinomial, L2, lbfgs), loss = cross-entropy
doctor  -> LinearSVC (one-vs-rest, L2, squared hinge loss)
Both use class_weight="balanced". C (inverse regularisation strength) is the
one hyperparameter, chosen on the validation split by macro F1.
"""
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC


def make(task, C, seed=42):
    clf = (LogisticRegression(C=C, max_iter=3000, class_weight="balanced", random_state=seed)
           if task == "urgency" else
           LinearSVC(C=C, class_weight="balanced", random_state=seed))
    return Pipeline([
        ("tfidf", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=1, sublinear_tf=False)),
        ("clf", clf),
    ])


def majority():
    """The floor every model must beat: always predict the most frequent class."""
    return DummyClassifier(strategy="most_frequent")
