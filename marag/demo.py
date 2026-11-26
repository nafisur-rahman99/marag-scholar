"""Live demo: python -m marag.demo "your question" [--baseline]

Prints the agent message trace (handoffs), judge scores and adaptive threshold,
the passages used as evidence, and the final cited answer.
"""
from __future__ import annotations

import argparse
import sys
import textwrap

from .agents import BaselineRAG, MultiAgentRAG, cite_tag, format_trace

BAR = "=" * 100


def show(out: dict, title: str):
    print(f"\n{BAR}\n{title}\n{BAR}")
    if out.get("trace"):
        print("\n--- Agent messages ---")
        print(format_trace(out["trace"]))
    print("\n--- Evidence passages given to the answer generator ---")
    for p in out["context"]:
        print(f"{cite_tag(p)} {p['title']}")
        print(textwrap.indent(textwrap.fill(" ".join(p["text"].split()[:70]) + " ...", 96), "    "))
    print("\n--- Final answer ---")
    print(textwrap.fill(out["answer"], 100))
    u = out["usage"]
    extra = f" | verifier verdict: {out['verdict']}" if out.get("verdict") else ""
    print(f"\n[latency {out['latency_s']:.2f}s | LLM calls {u.calls} | tokens {u.total_tokens}{extra}]")
    if u.by_agent:
        print("[per agent] " + ", ".join(f"{a}: {v['calls']} call(s)/{v['tokens']} tok" for a, v in u.by_agent.items()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("question", nargs="+")
    ap.add_argument("--baseline", action="store_true", help="also run the single-agent baseline for comparison")
    args = ap.parse_args()
    q = " ".join(args.question)
    ma = MultiAgentRAG()
    show(ma.answer(q), f"MULTI-AGENT RAG  |  Q: {q}")
    if args.baseline:
        show(BaselineRAG(ma.retriever_agent.r, ma.llm).answer(q), f"BASELINE (single-agent) RAG  |  Q: {q}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
