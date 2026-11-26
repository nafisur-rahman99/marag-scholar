"""Relevance labels: a chunk is relevant to a question if it comes from a gold paper
and matches one of that paper's evidence regexes (see data/testset.json)."""
import json
import re


def load_set(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)["questions"]


def relevant_ids(q: dict, chunks: list[dict]) -> set[str]:
    rel = set()
    for label, pats in q.get("evidence", {}).items():
        for c in chunks:
            if c["label"] == label and any(re.search(p, c["text"], re.I) for p in pats):
                rel.add(c["chunk_id"])
    return rel
