"""Download the 14 open-access arXiv papers that form the knowledge corpus."""
import pathlib
import urllib.request

from marag.ingest import CATALOG

out = pathlib.Path("data/pdfs")
out.mkdir(parents=True, exist_ok=True)
for arxiv_id in CATALOG:
    dst = out / f"{arxiv_id}.pdf"
    if not dst.exists():
        req = urllib.request.Request(f"https://arxiv.org/pdf/{arxiv_id}", headers={"User-Agent": "Mozilla/5.0"})
        dst.write_bytes(urllib.request.urlopen(req, timeout=60).read())
        print("downloaded", dst)
