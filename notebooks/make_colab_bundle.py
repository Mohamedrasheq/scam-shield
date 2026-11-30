"""Builds scam-shield-colab.zip (upload it to the top of Google Drive) for notebooks/01_train_v2.ipynb.
Run: .venv/bin/python notebooks/make_colab_bundle.py"""
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = {
    "splits_v2/train.csv": "data/splits_v2/train.csv",
    "splits_v2/val.csv": "data/splits_v2/val.csv",
    "splits_v2/test.csv": "data/splits_v2/test.csv",
    "splits_v2/split_report.txt": "data/splits_v2/split_report.txt",
    "text_utils.py": "text_utils.py",
    "sameness.py": "generation/sameness.py",          # template check for the v1 near-copy filter
    "v1_train.csv": "data/splits/train.csv",          # v1's training set: for the fair v1-vs-v2 comparison
}
out = ROOT / "scam-shield-colab.zip"
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for arc, src in FILES.items():
        z.write(ROOT / src, arc)
print(f"wrote {out} ({out.stat().st_size / 1e6:.1f} MB): " + ", ".join(FILES))
