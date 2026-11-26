"""Run all systems on the test set and score them.

Systems
  baseline        conventional single-agent RAG (retrieve top-5 for the raw question, answer once)
  multiagent      full system: Planner, Retriever, Predictor, Judge, Answerer, Verifier (+feedback loop)
  ma_no_verifier  ablation: draft answer of the full run (= system without Verifier / feedback loop)
  ma_no_judge     ablation: Predictor+Judge removed, top-5 fused passages go straight to the Answerer

Metrics (per question, averaged)
  correct      LLM-judge rubric vs. reference answer: 1 / 0.5 / 0 (unanswerable: 1 iff the system abstains)
  token_f1     SQuAD-style token F1 vs. reference answer (answerable questions)
  faithful     fraction of answer claims supported by the passages given to the generator (LLM judge, RAGAs-style);
               computed on questions where the system did not abstain
  ctx_precision / ctx_recall   labeled relevant passages among / covered by the generator's context
  cite_precision               fraction of cited passages that are labeled relevant
  latency_s, llm_calls, tokens efficiency
Usage:  python -m marag.evaluate [--set data/testset.json] [--systems baseline,multiagent,ma_no_judge]
"""
from __future__ import annotations

import argparse
import json
import re
import string
import time
from collections import Counter
from pathlib import Path

from .agents import INSUFFICIENT, BaselineRAG, MultiAgentRAG, cite_tag
from .config import CFG
from .labels import load_set, relevant_ids
from .llm import LLM, parse_json
from .retriever import HybridRetriever

RESULTS = Path(CFG["paths"]["results"])
ABSTAIN_RE = re.compile(r"INSUFFICIENT_EVIDENCE|do not contain|does not contain|not (mentioned|stated|provided)|no information", re.I)
CITE_RE = re.compile(r"\[([A-Za-z\-]+#\d+)")


def abstained(ans: str) -> bool:
    return ans.strip().startswith(INSUFFICIENT) or bool(ABSTAIN_RE.search(ans[:200]))


def _norm(s: str) -> list[str]:
    s = re.sub(r"\[[^\]]*\]", " ", s.lower())                  # drop citation tags
    s = "".join(ch for ch in s if ch not in string.punctuation)
    s = re.sub(r"\b(a|an|the)\b", " ", s)
    return s.split()


def token_f1(pred: str, ref: str) -> float:
    p, r = _norm(pred), _norm(ref)
    common = Counter(p) & Counter(r)
    same = sum(common.values())
    if not p or not r or same == 0:
        return 0.0
    prec, rec = same / len(p), same / len(r)
    return 2 * prec * rec / (prec + rec)


JUDGE_PROMPT = """You are grading a question-answering system for an MSc course. Be strict and consistent.

Question: {q}
Reference answer: {ref}
System answer: {ans}

Passages that were given to the system:
{ctx}

Tasks:
1. correctness: compare the system answer with the reference answer. 1 = contains the key facts of the reference
   with no contradicting error; 0.5 = partially correct or missing an important part; 0 = wrong or no answer.
2. claims: split the system answer into atomic factual claims (ignore citation tags). For each claim decide if it is
   explicitly supported by the passages above (not by your own knowledge).
Return JSON: {{"correctness": 0|0.5|1, "claims": [{{"claim": "...", "supported": true|false}}]}}"""


class Grader:
    def __init__(self):
        self.llm = LLM(CFG["llm"]["judge"])

    def grade(self, q: dict, ans: str, ctx: list[dict]) -> dict:
        ctx_txt = "\n\n".join(f"{cite_tag(p)} {' '.join(p['text'].split()[:200])}" for p in ctx) or "(none)"
        msg = JUDGE_PROMPT.format(q=q["question"], ref=q["answer"], ans=ans, ctx=ctx_txt)
        out = parse_json(self.llm.chat([{"role": "user", "content": msg}], agent="grader", json_mode=True, max_tokens=700))
        claims = [c for c in out.get("claims", []) if isinstance(c, dict)]
        sup = sum(bool(c.get("supported")) for c in claims)
        try:
            corr = float(out.get("correctness", 0))
        except (TypeError, ValueError):
            corr = 0.0
        return {"correct": min(max(corr, 0.0), 1.0), "faithful": (sup / len(claims)) if claims else None,
                "claims": claims}


def score(q: dict, rec: dict, chunks: list[dict], grader: Grader) -> dict:
    ans, ctx = rec["answer"], rec["context"]
    rel = relevant_ids(q, chunks)
    ctx_ids = [c["chunk_id"] for c in ctx]
    cites = CITE_RE.findall(ans)
    abst = abstained(ans)
    m = {"abstained": abst}
    if q["type"] == "unanswerable":
        m.update(correct=1.0 if abst else 0.0, token_f1=None)
        m["faithful"] = None if abst else grader.grade(q, ans, ctx)["faithful"]
    elif abst:
        m.update(correct=0.0, token_f1=0.0, faithful=None)
    else:
        g = grader.grade(q, ans, ctx)
        m.update(correct=g["correct"], token_f1=token_f1(ans, q["answer"]), faithful=g["faithful"], claims=g["claims"])
    if rel:
        hit = len(rel & set(ctx_ids))
        m["ctx_precision"] = hit / len(ctx_ids) if ctx_ids else 0.0
        m["ctx_recall"] = hit / len(rel)
        m["cite_precision"] = (sum(c in rel for c in cites) / len(cites)) if cites else None
    m["cites_in_context"] = (sum(c in ctx_ids for c in cites) / len(cites)) if cites else None
    return m


def run_system(name: str, system, qs: list[dict], chunks, grader, from_records: dict | None = None):
    path = RESULTS / f"{name}.jsonl"
    done = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            done[r["id"]] = r
    with path.open("a", encoding="utf-8") as f:
        for i, q in enumerate(qs, 1):
            if q["id"] in done:
                continue
            if from_records is not None:          # ablation derived from the full run's intermediate state
                full = from_records[q["id"]]
                out = {"answer": full["draft_answer"], "context": full["draft_context"],
                       "latency_s": full["latency_no_verifier"], "usage": full["usage_no_verifier"]}
            else:
                o = system.answer(q["question"])
                u = o["usage"]
                out = {"answer": o["answer"], "context": o["context"], "latency_s": o["latency_s"],
                       "usage": {"calls": u.calls, "prompt_tokens": u.prompt_tokens,
                                 "completion_tokens": u.completion_tokens, "by_agent": u.by_agent}}
                if "draft_answer" in o:
                    out["draft_answer"], out["draft_context"] = o["draft_answer"], o["draft_context"]
                    out["verdict"] = o["verdict"]
                    out["trace"] = [{"from": m.sender, "to": m.receiver, "kind": m.kind, "payload": m.payload}
                                    for m in o["trace"]]
                    _no_verifier_cost(out, o)
            out["metrics"] = score(q, out, chunks, grader)
            rec = {"id": q["id"], "type": q["type"], "question": q["question"], **out}
            rec["context"] = [{k: c[k] for k in ("chunk_id", "page_start", "page_end", "text")} for c in out["context"]]
            if "draft_context" in rec:
                rec["draft_context"] = [{k: c[k] for k in ("chunk_id", "page_start", "page_end", "text", "title")} for c in rec["draft_context"]]
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()
            done[q["id"]] = rec
            m = rec["metrics"]
            print(f"[{name}] {i:>2}/{len(qs)} {q['id']} correct={m['correct']} faithful={m.get('faithful')} "
                  f"latency={rec['latency_s']:.1f}s calls={rec['usage']['calls']}", flush=True)
    return [done[q["id"]] for q in qs]


def _no_verifier_cost(out: dict, o: dict):
    """Cost of the pipeline up to (and including) the first Answerer message = 'without Verifier' ablation."""
    msgs = o["trace"]
    first_ans = next(i for i, m in enumerate(msgs) if m.kind == "draft_answer")
    by = {}
    agents_seen = Counter(m.sender for m in msgs[: first_ans + 1])
    total_by = o["usage"].by_agent
    calls = tokens = 0
    for agent, info in total_by.items():
        # the first round uses exactly one call of each agent that spoke before the draft
        if agents_seen.get(agent):
            per_call = info["tokens"] / info["calls"]
            calls += 1
            tokens += per_call
            by[agent] = {"calls": 1, "tokens": per_call}
    frac = (msgs[first_ans].t - msgs[0].t) / max(msgs[-1].t - msgs[0].t, 1e-9)
    out["usage_no_verifier"] = {"calls": calls, "prompt_tokens": tokens, "completion_tokens": 0, "by_agent": by}
    out["latency_no_verifier"] = o["latency_s"] * frac if len(msgs) > 1 else o["latency_s"]


def summarize(records: list[dict]) -> dict:
    def mean(key, subset=None):
        vals = [r["metrics"].get(key) for r in (subset or records)]
        vals = [v for v in vals if v is not None]
        return (sum(vals) / len(vals), len(vals)) if vals else (None, 0)

    ans = [r for r in records if r["type"] != "unanswerable"]
    una = [r for r in records if r["type"] == "unanswerable"]
    tok = [r["usage"]["prompt_tokens"] + r["usage"]["completion_tokens"] for r in records]
    s = {
        "n": len(records),
        "accuracy_all": mean("correct")[0],
        "accuracy_answerable": mean("correct", ans)[0],
        "accuracy_factual": mean("correct", [r for r in ans if r["type"] == "factual"])[0],
        "accuracy_comparison": mean("correct", [r for r in ans if r["type"] == "comparison"])[0],
        "abstain_unanswerable": mean("correct", una)[0] if una else None,
        "false_abstain_rate": sum(r["metrics"]["abstained"] for r in ans) / len(ans),
        "token_f1": mean("token_f1", ans)[0],
        "faithfulness": mean("faithful")[0],
        "faithfulness_n": mean("faithful")[1],
        "ctx_precision": mean("ctx_precision", ans)[0],
        "ctx_recall": mean("ctx_recall", ans)[0],
        "cite_precision": mean("cite_precision", ans)[0],
        "cites_in_context": mean("cites_in_context")[0],
        "latency_s": sum(r["latency_s"] for r in records) / len(records),
        "llm_calls": sum(r["usage"]["calls"] for r in records) / len(records),
        "tokens": sum(tok) / len(tok),
    }
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="data/testset.json")
    ap.add_argument("--systems", default="baseline,multiagent,ma_no_verifier,ma_no_judge")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--out", default=CFG["paths"]["results"])
    args = ap.parse_args()
    global RESULTS
    RESULTS = Path(args.out)
    RESULTS.mkdir(parents=True, exist_ok=True)
    qs = load_set(args.set)[: args.limit or None]
    retriever = HybridRetriever()
    llm = LLM()
    grader = Grader()
    systems = args.systems.split(",")
    all_recs = {}
    t0 = time.time()
    for name in systems:
        if name == "baseline":
            recs = run_system(name, BaselineRAG(retriever, llm), qs, retriever.chunks, grader)
        elif name == "multiagent":
            recs = run_system(name, MultiAgentRAG(retriever, llm), qs, retriever.chunks, grader)
        elif name == "ma_no_verifier":
            full = all_recs.get("multiagent") or run_system("multiagent", MultiAgentRAG(retriever, llm), qs, retriever.chunks, grader)
            recs = run_system(name, None, qs, retriever.chunks, grader, from_records={r["id"]: r for r in full})
        elif name == "ma_no_judge":
            recs = run_system(name, MultiAgentRAG(retriever, llm, use_judge=False), qs, retriever.chunks, grader)
        else:
            raise SystemExit(f"unknown system {name}")
        all_recs[name] = recs
    summary = {name: summarize(r) for name, r in all_recs.items()}
    summary["_config"] = {"generator": CFG["llm"]["model"], "judge": CFG["llm"]["judge_model"],
                          "provider": CFG["llm"]["provider"], "judge_provider": CFG["llm"]["judge"]["provider"], "retrieval": CFG["retrieval"],
                          "agents": CFG["agents"], "chunking": CFG["chunking"], "test_set": args.set,
                          "n_questions": len(qs)}
    (RESULTS / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"done in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
