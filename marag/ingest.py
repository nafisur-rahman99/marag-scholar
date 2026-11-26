"""Document ingestion: PDF -> cleaned page text -> overlapping word-window chunks.

Each chunk keeps provenance (doc_id, title, page range, chunk index) so that
answers can cite "Document, page, passage" as required by the project spec.
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

from pypdf import PdfReader

from .config import CFG

# Short human-readable labels for the corpus (arXiv id -> citation label/title).
CATALOG = {
    "2002.08909": ("REALM", "REALM: Retrieval-Augmented Language Model Pre-Training (Guu et al., ICML 2020)"),
    "2004.04906": ("DPR", "Dense Passage Retrieval for Open-Domain Question Answering (Karpukhin et al., EMNLP 2020)"),
    "2005.11401": ("RAG", "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks (Lewis et al., NeurIPS 2020)"),
    "2007.01282": ("FiD", "Leveraging Passage Retrieval with Generative Models for Open Domain QA (Izacard & Grave, EACL 2021)"),
    "2201.11903": ("CoT", "Chain-of-Thought Prompting Elicits Reasoning in Large Language Models (Wei et al., NeurIPS 2022)"),
    "2210.03629": ("ReAct", "ReAct: Synergizing Reasoning and Acting in Language Models (Yao et al., ICLR 2023)"),
    "2212.10496": ("HyDE", "Precise Zero-Shot Dense Retrieval without Relevance Labels (Gao et al., ACL 2023)"),
    "2305.06983": ("FLARE", "Active Retrieval Augmented Generation (Jiang et al., EMNLP 2023)"),
    "2307.03172": ("LostMiddle", "Lost in the Middle: How Language Models Use Long Contexts (Liu et al., TACL 2024)"),
    "2309.15217": ("RAGAs", "RAGAs: Automated Evaluation of Retrieval Augmented Generation (Es et al., EACL 2024)"),
    "2310.11511": ("Self-RAG", "Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection (Asai et al., ICLR 2024)"),
    "2312.10997": ("RAG-Survey", "Retrieval-Augmented Generation for Large Language Models: A Survey (Gao et al., 2023)"),
    "2401.15884": ("CRAG", "Corrective Retrieval Augmented Generation (Yan et al., 2024)"),
    "2501.00332": ("MAIN-RAG", "MAIN-RAG: Multi-Agent Filtering Retrieval-Augmented Generation (Chang et al., ACL 2025)"),
}


def clean_text(text: str) -> str:
    """Normalise unicode, repair hyphenated line breaks, collapse whitespace."""
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r"arXiv:\d{4}\.\d{4,5}v\d+\s*\[[^\]]+\]\s*\d+\s+\w+\s+\d{4}", " ", text)  # arXiv margin stamp
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)        # de-hyphenate across line breaks
    text = text.replace("\n", " ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def chunk_pages(pages: list[str], size: int, overlap: int):
    """Sliding word window over the whole document, tracking source pages."""
    words, page_of = [], []
    for pno, ptxt in enumerate(pages, start=1):
        w = ptxt.split()
        words.extend(w)
        page_of.extend([pno] * len(w))
    step = size - overlap
    for start in range(0, max(len(words) - overlap, 1), step):
        end = min(start + size, len(words))
        if end - start < 40:  # drop tiny trailing fragments
            break
        yield " ".join(words[start:end]), page_of[start], page_of[end - 1]


def build_chunks() -> list[dict]:
    pdf_dir = Path(CFG["paths"]["pdf_dir"])
    chunks = []
    for pdf in sorted(pdf_dir.glob("*.pdf")):
        doc_id = pdf.stem
        label, title = CATALOG.get(doc_id, (doc_id, doc_id))
        reader = PdfReader(str(pdf))
        pages = [clean_text(p.extract_text() or "") for p in reader.pages]
        # Stop at the references section: bibliography text is retrieval noise.
        # Appendices after the bibliography are also dropped (documented limitation).
        for i, p in enumerate(pages):
            m = re.search(r"(?:^|\s)(?:References|REFERENCES|Bibliography)\s+(?=[A-Z\[])", p)
            if i >= 3 and m:
                pages = pages[:i] + [p[: m.start()]]
                break
        for n, (txt, p0, p1) in enumerate(chunk_pages(pages, CFG["chunking"]["size_words"], CFG["chunking"]["overlap_words"])):
            chunks.append({
                "chunk_id": f"{label}#{n}",
                "doc_id": doc_id,
                "label": label,
                "title": title,
                "page_start": p0,
                "page_end": p1,
                "text": txt,
            })
    return chunks


def main():
    chunks = build_chunks()
    out = Path(CFG["paths"]["chunks"])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(json.dumps(c, ensure_ascii=False) for c in chunks), encoding="utf-8")
    docs = {c["label"] for c in chunks}
    print(f"Wrote {len(chunks)} chunks from {len(docs)} documents -> {out}")


if __name__ == "__main__":
    main()
