"""Download the Russian medical Q&A forum dataset (blinoff/medical_qa_ru_data).

    python scripts/fetch_medqa.py

190 335 patient questions from a Russian medical forum, with the forum section
they were posted in. Licence: not stated by the publisher ("unknown"). The
project uses it for non-commercial coursework only and does NOT redistribute
the texts: the raw file and data/processed/complaints.csv are git-ignored, and
only the ids of the sampled rows (data/processed/split_ids.csv) are committed.
"""
import hashlib
import urllib.request
from pathlib import Path

URL = ("https://huggingface.co/datasets/blinoff/medical_qa_ru_data/"
       "resolve/main/medical_qa_ru_data.csv")
OUT = Path(__file__).resolve().parents[1] / "data" / "external" / "medqa_raw" / "medical_qa_ru_data.csv"
SIZE = 265_838_965
SHA256 = "6aca4fb6dae499745c9ca1dfad8a0ade809573daf228c923fdf846ba4a639b50"

OUT.parent.mkdir(parents=True, exist_ok=True)
if not OUT.exists() or OUT.stat().st_size != SIZE:
    print("downloading", URL, "(266 MB)")
    urllib.request.urlretrieve(URL, OUT)
print(OUT, OUT.stat().st_size, "bytes")
digest = hashlib.sha256(OUT.read_bytes()).hexdigest()
print("sha256", digest, "OK" if digest == SHA256 else "MISMATCH — the source file changed")
