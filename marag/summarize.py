"""Recompute results/summary.json from the per-question records of every system."""
import json
from pathlib import Path

from .config import CFG
from .evaluate import summarize

res = Path(CFG["paths"]["results"])
S = json.loads((res / "summary.json").read_text())
for name in ["baseline", "multiagent", "ma_no_verifier", "ma_no_judge"]:
    f = res / f"{name}.jsonl"
    if f.exists():
        recs = [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
        assert len({r["id"] for r in recs}) == len(recs) == 40, (name, len(recs))
        S[name] = summarize(recs)
(res / "summary.json").write_text(json.dumps(S, indent=2), encoding="utf-8")
print("systems:", [k for k in S if not k.startswith("_")])
