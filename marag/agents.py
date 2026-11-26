"""Multi-agent RAG inspired by MAIN-RAG (Chang et al., ACL 2025).

Adopted from MAIN-RAG
  * Agent-1 Predictor   - answers the query from EACH candidate passage alone -> Doc-Q-A triplets
  * Agent-2 Judge       - scores how well each passage supports its (Q, A) pair
  * Adaptive judge bar  - tau_q = mean(scores) - n * std(scores); keep score >= tau_q, sort descending
  * Agent-3 Final-Predictor (here: AnswerAgent) - answers from the filtered, ordered list
Adapted / extended
  * Judge emits a verbalised 0-10 score (hosted free APIs do not expose token log-probs;
    MAIN-RAG uses log P("Yes") - log P("No")). Triplets are judged in one batched call.
  * QueryPlannerAgent decomposes the question into focused sub-queries (cf. HyDE / query rewriting).
  * RetrieverAgent merges multi-query hybrid retrieval with reciprocal-rank fusion.
  * VerifierAgent checks citation support and can send feedback to the planner for
    one extra retrieval round, or make the system abstain (cf. CRAG / Self-RAG critique).
All agents communicate only through typed messages recorded on a shared Blackboard,
which is what the demo prints as the agent trace.
"""
from __future__ import annotations

import json
import re
import statistics
import time
from dataclasses import dataclass, field

from .config import CFG
from .llm import LLM, Usage, parse_json
from .retriever import HybridRetriever

INSUFFICIENT = "INSUFFICIENT_EVIDENCE"


# --------------------------------------------------------------------------- messaging
@dataclass
class Message:
    sender: str
    receiver: str
    kind: str
    payload: dict
    t: float = field(default_factory=time.perf_counter)


@dataclass
class Blackboard:
    question: str
    messages: list[Message] = field(default_factory=list)
    usage: Usage = field(default_factory=Usage)

    def post(self, sender, receiver, kind, **payload) -> Message:
        m = Message(sender, receiver, kind, payload)
        self.messages.append(m)
        return m


def cite_tag(p: dict) -> str:
    pages = f"p.{p['page_start']}" if p["page_start"] == p["page_end"] else f"pp.{p['page_start']}-{p['page_end']}"
    return f"[{p['chunk_id']}, {pages}]"


def passages_block(passages: list[dict], max_words: int | None = None) -> str:
    out = []
    for i, p in enumerate(passages, 1):
        text = p["text"] if max_words is None else " ".join(p["text"].split()[:max_words])
        out.append(f"(P{i}) {cite_tag(p)} {p['title']}\n{text}")
    return "\n\n".join(out)


ANSWER_SYSTEM = (
    "You are a teaching assistant for an MSc course on retrieval-augmented generation and LLMs. "
    "Answer ONLY from the numbered passages. Every factual sentence must end with the citation tag(s) "
    "of the passage(s) supporting it, copied exactly, e.g. [RAG#12, p.4]. Be concise (at most 4 sentences). "
    f"If the passages do not contain the information needed, reply exactly: {INSUFFICIENT}: <what is missing>."
)


def answer_messages(question: str, passages: list[dict]) -> list[dict]:
    ctx = "\n\n".join(f"{cite_tag(p)} {p['title']}\n{p['text']}" for p in passages)
    return [{"role": "system", "content": ANSWER_SYSTEM},
            {"role": "user", "content": f"Passages:\n{ctx}\n\nQuestion: {question}\nAnswer:"}]


def fix_citations(answer: str, passages: list[dict]) -> str:
    """Map any '[P2]'-style references the model may still emit to the real citation tags."""
    def sub(m):
        i = int(m.group(1)) - 1
        return cite_tag(passages[i]) if 0 <= i < len(passages) else m.group(0)
    return re.sub(r"\[P(\d+)\]", sub, answer)


# --------------------------------------------------------------------------- agents
class QueryPlannerAgent:
    name = "Planner"

    def __init__(self, llm: LLM):
        self.llm = llm

    def run(self, bb: Blackboard, feedback: str | None = None) -> list[str]:
        prompt = (
            "Decompose the student's question into 1-3 short, self-contained search queries for a corpus of "
            "research papers on RAG, retrieval and LLM reasoning (REALM, DPR, RAG, FiD, CoT, ReAct, HyDE, FLARE, "
            "Lost in the Middle, RAGAs, Self-RAG, CRAG, MAIN-RAG, a RAG survey). Use 1 query for simple factual "
            "questions and one query per entity/aspect for comparisons. Expand acronyms where helpful.\n"
            'Return JSON: {"type": "factual|comparison|explanation", "queries": ["..."]}\n\n'
            f"Question: {bb.question}"
        )
        if feedback:
            prompt += f"\n\nA previous attempt lacked evidence. Verifier feedback: {feedback}\nWrite NEW queries targeting the missing information."
        out = parse_json(self.llm.chat([{"role": "user", "content": prompt}], bb.usage, self.name, json_mode=True))
        queries = [q for q in out.get("queries", []) if isinstance(q, str) and q.strip()][:3] or [bb.question]
        if not feedback and bb.question not in queries:
            queries = [bb.question] + queries[:2]          # always keep the original question
        bb.post(self.name, "Retriever", "plan", qtype=out.get("type", "?"), queries=queries, feedback=feedback)
        return queries


class RetrieverAgent:
    """Tool-using agent: runs hybrid search per sub-query and fuses rankings (RRF)."""
    name = "Retriever"

    def __init__(self, retriever: HybridRetriever):
        self.r = retriever

    def run(self, bb: Blackboard, queries: list[str], exclude: set[str] = frozenset(), k: int | None = None) -> list[dict]:
        k = k or CFG["retrieval"]["top_k"]
        fused, best = {}, {}
        for q in queries:
            for rank, p in enumerate(self.r.search(q, k=k)):
                cid = p["chunk_id"]
                if cid in exclude:
                    continue
                fused[cid] = fused.get(cid, 0.0) + 1.0 / (60 + rank)
                best.setdefault(cid, p)
        ranked = sorted(fused, key=fused.get, reverse=True)[:k]
        cands = [best[c] for c in ranked]
        bb.post(self.name, "Predictor", "candidates", ids=[c["chunk_id"] for c in cands])
        return cands


class PredictorAgent:
    """MAIN-RAG Agent-1: answer the question from each passage independently."""
    name = "Predictor"

    def __init__(self, llm: LLM):
        self.llm = llm

    def run(self, bb: Blackboard, cands: list[dict]) -> dict[str, str]:
        prompt = (
            "For EACH passage below, answer the question using ONLY that single passage, in at most 15 words. "
            'If that passage does not help, answer "no answer".\n'
            'Return JSON: {"answers": {"P1": "...", "P2": "...", ...}}\n\n'
            f"Question: {bb.question}\n\n{passages_block(cands)}"
        )
        out = parse_json(self.llm.chat([{"role": "user", "content": prompt}], bb.usage, self.name, json_mode=True))
        ans = out.get("answers", {}) if isinstance(out.get("answers"), dict) else {}
        triplets = {c["chunk_id"]: str(ans.get(f"P{i}", "no answer")) for i, c in enumerate(cands, 1)}
        bb.post(self.name, "Judge", "doc_q_a_triplets", answers=triplets)
        return triplets


class JudgeAgent:
    """MAIN-RAG Agent-2 + adaptive judge bar."""
    name = "Judge"

    def __init__(self, llm: LLM):
        self.llm = llm

    def score(self, bb: Blackboard, cands: list[dict], triplets: dict[str, str]) -> dict[str, float]:
        items = []
        for i, c in enumerate(cands, 1):
            body = c["text"]
            items.append(f"(P{i}) {c['title']}\n{body}\nCandidate answer: {triplets.get(c['chunk_id'], 'no answer')}")
        prompt = (
            "You are a strict relevance judge. For each Document-Question-Answer triplet, judge whether the "
            "document contains information that supports answering the question (and the candidate answer). "
            "Give an integer score 0-10 (10 = directly answers it, 5 = related background only, 0 = irrelevant). "
            'Return JSON: {"scores": {"P1": int, "P2": int, ...}}\n\n'
            f"Question: {bb.question}\n\n" + "\n\n".join(items)
        )
        out = parse_json(self.llm.chat([{"role": "user", "content": prompt}], bb.usage, self.name, json_mode=True))
        raw = out.get("scores", {}) if isinstance(out.get("scores"), dict) else {}
        scores = {}
        for i, c in enumerate(cands, 1):
            try:
                scores[c["chunk_id"]] = float(raw.get(f"P{i}", 0))
            except (TypeError, ValueError):
                scores[c["chunk_id"]] = 0.0
        return scores

    @staticmethod
    def adaptive_filter(cands: list[dict], scores: dict[str, float], n: float, max_kept: int):
        vals = list(scores.values())
        mu = statistics.mean(vals)
        sd = statistics.pstdev(vals) if len(vals) > 1 else 0.0
        tau = mu - n * sd
        kept = [c for c in cands if scores[c["chunk_id"]] >= tau and scores[c["chunk_id"]] > 0]
        kept.sort(key=lambda c: scores[c["chunk_id"]], reverse=True)   # descending order (MAIN-RAG default)
        return kept[:max_kept], tau

    def run(self, bb: Blackboard, cands, triplets):
        scores = self.score(bb, cands, triplets)
        kept, tau = self.adaptive_filter(cands, scores, CFG["agents"]["judge_bar_n"], CFG["agents"]["max_kept"])
        bb.post(self.name, "Answerer", "filtered", scores=scores, tau=round(tau, 2),
                kept=[c["chunk_id"] for c in kept])
        return kept, scores


class AnswerAgent:
    """MAIN-RAG Agent-3 (Final-Predictor) with mandatory passage citations."""
    name = "Answerer"

    def __init__(self, llm: LLM):
        self.llm = llm

    def run(self, bb: Blackboard, passages: list[dict]) -> str:
        if not passages:
            ans = f"{INSUFFICIENT}: no passage passed the relevance filter."
        else:
            ans = fix_citations(self.llm.chat(answer_messages(bb.question, passages), bb.usage, self.name).strip(), passages)
        bb.post(self.name, "Verifier", "draft_answer", answer=ans, context=[p["chunk_id"] for p in passages])
        return ans


class VerifierAgent:
    name = "Verifier"

    def __init__(self, llm: LLM):
        self.llm = llm

    def run(self, bb: Blackboard, answer: str, passages: list[dict]) -> dict:
        if answer.startswith(INSUFFICIENT):
            v = {"verdict": "insufficient", "missing": answer.split(":", 1)[-1].strip(), "unsupported": []}
        else:
            prompt = (
                "Check the answer against the passages. A claim is supported only if the cited passage states it. "
                "verdict = 'supported' if all claims are supported and the question is fully answered; "
                "'partial' if some claims are unsupported or part of the question is unanswered; "
                "'unsupported' if the main claim is not supported.\n"
                'Return JSON: {"verdict": "supported|partial|unsupported", "unsupported": ["claim", ...], '
                '"missing": "what information is still needed, or empty"}\n\n'
                f"Question: {bb.question}\n\nPassages:\n{passages_block(passages)}\n\nAnswer: {answer}"
            )
            v = parse_json(self.llm.chat([{"role": "user", "content": prompt}], bb.usage, self.name, json_mode=True))
            v.setdefault("verdict", "supported")
        bb.post(self.name, "Planner", "verification", **v)
        return v


# --------------------------------------------------------------------------- orchestration
class MultiAgentRAG:
    def __init__(self, retriever: HybridRetriever | None = None, llm: LLM | None = None,
                 use_judge: bool = True, use_verifier: bool = True, use_planner: bool = True):
        self.llm = llm or LLM()
        self.retriever_agent = RetrieverAgent(retriever or HybridRetriever())
        self.planner = QueryPlannerAgent(self.llm)
        self.predictor = PredictorAgent(self.llm)
        self.judge = JudgeAgent(self.llm)
        self.answerer = AnswerAgent(self.llm)
        self.verifier = VerifierAgent(self.llm)
        self.use_judge, self.use_verifier, self.use_planner = use_judge, use_verifier, use_planner

    def _select(self, bb, cands):
        if not self.use_judge:          # ablation: keep the top passages by retrieval rank, no filtering
            kept = cands[: CFG["agents"]["max_kept"]]
            bb.post("Retriever", "Answerer", "unfiltered", kept=[c["chunk_id"] for c in kept])
            return kept
        triplets = self.predictor.run(bb, cands)
        kept, _ = self.judge.run(bb, cands, triplets)
        return kept

    def answer(self, question: str) -> dict:
        t0 = time.perf_counter()
        bb = Blackboard(question)
        queries = self.planner.run(bb) if self.use_planner else [question]
        cands = self.retriever_agent.run(bb, queries)
        kept = self._select(bb, cands)
        draft = ans = self.answerer.run(bb, kept)
        draft_ctx = list(kept)
        verdict = {"verdict": "skipped"}
        if self.use_verifier:
            verdict = self.verifier.run(bb, ans, kept)
            rounds = 0
            while verdict.get("verdict") != "supported" and rounds < CFG["agents"]["max_feedback_rounds"]:
                rounds += 1
                feedback = verdict.get("missing") or "; ".join(verdict.get("unsupported", [])) or "more specific evidence"
                queries = self.planner.run(bb, feedback=str(feedback)) if self.use_planner else [f"{question} {feedback}"]
                new = self.retriever_agent.run(bb, queries, exclude={c["chunk_id"] for c in cands})
                pool = {c["chunk_id"]: c for c in kept + new}
                cands = cands + new
                kept = self._select(bb, list(pool.values()))
                ans = self.answerer.run(bb, kept)
                verdict = self.verifier.run(bb, ans, kept)
            if verdict.get("verdict") == "unsupported" and not ans.startswith(INSUFFICIENT):
                ans = f"{INSUFFICIENT}: the retrieved evidence does not support a reliable answer."
                bb.post("Orchestrator", "User", "abstain", reason="verifier rejected answer")
        return {
            "answer": ans,
            "context": kept,
            "draft_answer": draft,           # = output of the 'without verifier' ablation
            "draft_context": draft_ctx,
            "verdict": verdict.get("verdict"),
            "latency_s": bb.usage.latency(time.perf_counter() - t0),
            "usage": bb.usage,
            "trace": bb.messages,
        }


class BaselineRAG:
    """Conventional single-agent RAG: retrieve top-k for the raw question, generate once."""

    def __init__(self, retriever: HybridRetriever | None = None, llm: LLM | None = None):
        self.r = retriever or HybridRetriever()
        self.llm = llm or LLM()

    def answer(self, question: str) -> dict:
        t0 = time.perf_counter()
        usage = Usage()
        ctx = self.r.search(question, k=CFG["agents"]["max_kept"])
        ans = fix_citations(self.llm.chat(answer_messages(question, ctx), usage, "Baseline").strip(), ctx)
        return {"answer": ans, "context": ctx, "latency_s": usage.latency(time.perf_counter() - t0), "usage": usage, "trace": []}


def format_trace(messages: list[Message]) -> str:
    lines = []
    t0 = messages[0].t if messages else 0
    for m in messages:
        payload = json.dumps(m.payload, ensure_ascii=False)
        if len(payload) > 600:
            payload = payload[:600] + " ..."
        lines.append(f"[{m.t - t0:6.2f}s] {m.sender:>9} -> {m.receiver:<9} {m.kind:<16} {payload}")
    return "\n".join(lines)
