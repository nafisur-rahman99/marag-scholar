# MARAG-Scholar — Multi-Agent RAG Course Assistant

AI506 midterm project (MSc in Computer Science and Engineering) — **A. S. M. Nafisur Rahman (ID 2025-1-96-008)**

A multi-agent Retrieval-Augmented Generation system that answers student questions about
research papers on RAG, dense retrieval and LLM reasoning, with page-level citations. The design is
inspired by **MAIN-RAG: Multi-Agent Filtering Retrieval-Augmented Generation** (Chang et al., ACL 2025):
a Predictor, a Judge with an adaptive judge bar, and a Final-Predictor filter noisy retrieved
passages. We extend it with a Query Planner and a Verifier feedback loop, and compare against a
conventional single-agent RAG baseline.

![architecture](figures/architecture.png)

## Agents

| # | Agent | Type | Input → Output |
|---|-------|------|----------------|
| 1 | Query Planner | LLM | question (+ verifier feedback) → 1–3 sub-queries |
| 2 | Retriever | tool | sub-queries → top-8 candidates (hybrid BM25 + MiniLM, reciprocal-rank fusion) |
| 3 | Predictor (MAIN-RAG Agent-1) | LLM | question + each passage → per-passage answer (Doc-Q-A triplets) |
| 4 | Judge (MAIN-RAG Agent-2) | LLM | triplets → 0–10 relevance scores; adaptive bar τ = μ − n·σ, keep ≥ τ, sort descending |
| 5 | Answerer (MAIN-RAG Agent-3) | LLM | filtered passages → answer with `[doc#chunk, page]` citations or `INSUFFICIENT_EVIDENCE` |
| 6 | Verifier | LLM | answer + passages → supported / partial / unsupported; triggers one re-retrieval round or abstention |

Agents communicate only through typed messages on a shared blackboard (`marag/agents.py`), which the demo prints.

## Setup

```bash
python -m pip install -r requirements.txt
python download_corpus.py            # 14 open-access arXiv papers -> data/pdfs/
python -m marag.ingest               # clean + chunk -> data/chunks.jsonl (443 chunks)
python -m marag.retriever            # build embedding index -> data/index.npz
cp .env.example .env                 # Windows: copy .env.example .env
                                     # then add a free Gemini key and a free Groq key (never commit .env)
```

Requirements: Python 3.10+ (tested on 3.14, Windows 11, CPU only, no GPU needed). The first run downloads the
`all-MiniLM-L6-v2` embedding model (~90 MB) from Hugging Face.

The LLM is reached through any OpenAI-compatible API. Defaults: generator (all agents + baseline)
`gemini-3.5-flash-lite` via `GEMINI_API_KEY` (free tier, temperature 0); evaluation grader `qwen/qwen3.8-27b` via
`GROQ_API_KEY` — a different model family. Override with `MARAG_PROVIDER`, `MARAG_MODEL`, `MARAG_KEY_ENV`
(name of the env var holding the key) and the `MARAG_JUDGE_*` equivalents (`marag/config.py`).

## Run

```bash
# live demo: agent trace, evidence passages, cited answer (+ baseline for comparison)
python -m marag.demo "How does MAIN-RAG compute the adaptive judge bar?" --baseline

# full evaluation on the 40-question test set (resumable; all LLM responses cached in data/llm_cache.sqlite)
python -m marag.evaluate --set data/testset.json --out results
# summary table and result figures (all numbers are read from results/)
python -m marag.summarize
python figures/make_charts.py
```

## Sample inputs and outputs

`samples/` contains complete demo runs (agent messages, evidence passages, cited answers, cost) for three test questions,
each followed by the single-agent baseline on the same question:

| File | Input question | What it shows |
|------|----------------|---------------|
| `samples/T30_success_feedback_loop.txt` | How does FLARE differ from the original RAG model in when retrieval happens? | Verifier finds missing evidence → Planner re-queries → correct, cited answer (baseline vague) |
| `samples/T32_failure_over_filtering.txt` | How do REALM and RAG differ in handling the document encoder and index during training? | Failure case: Judge under-scores a key passage, system abstains while the baseline answers |
| `samples/T37_unanswerable_abstention.txt` | Which vector database does the RAGAs paper recommend for production deployments? | Unanswerable question → `INSUFFICIENT_EVIDENCE` |

Example of an answer format: *"While original retrieve-and-generate setups only retrieve information once based on the
input, FLARE is an active retrieval method ... [FLARE#0, p.1, RAG-Survey#40, p.11]"*. Every per-question input and
output of all four systems (answer, passages used, agent trace, metrics) is in `results/*.jsonl`.

## Evaluation

* **Test set** `data/testset.json`: 40 hand-written questions — 26 factual, 9 cross-paper comparison, 5 unanswerable —
  with reference answers and evidence regexes that label the relevant passages. `data/devset.json` (6 questions) was the
  only data used for prompt/parameter tuning.
* **Metrics**: answer correctness (LLM-judge rubric 1/0.5/0; abstention counts as correct only for unanswerable questions),
  token F1, faithfulness (fraction of claims supported by the generator's passages, RAGAs-style), context precision/recall
  against labeled passages, citation precision, latency, LLM calls and tokens per query.
* **Systems**: single-agent baseline, full multi-agent system, and two ablations (without Verifier, without Predictor+Judge).

### Measured results (40 test questions, generator gemini-3.5-flash-lite, grader qwen/qwen3.8-27b)

| System | Accuracy | Token F1 | Faithfulness | Ctx precision | Ctx recall | Cite precision | Latency (s) | Tokens | LLM calls |
|---|---|---|---|---|---|---|---|---|---|
| Single-agent baseline | 76.2% | 0.29 | 1.00 | 0.22 | 0.40 | 0.61 | 3.2 | 2,023 | 1.0 |
| **Full multi-agent** | 83.8% | 0.36 | 1.00 | 0.55 | 0.58 | 0.74 | 10.2 | 10,899 | 5.6 |
| MA w/o Verifier | 80.0% | 0.35 | 1.00 | 0.52 | 0.58 | 0.72 | 6.2 | 7,726 | 3.9 |
| MA w/o Predictor+Judge | 76.2% | 0.31 | 0.99 | 0.25 | 0.44 | 0.58 | 6.7 | 4,454 | 3.4 |

Per question the full system wins 7 and loses 2 against the baseline (sign test p = 0.18, not significant at n = 40).
All numbers: `results/summary.json`; per-question records with answers, contexts and agent traces: `results/*.jsonl`.
An abandoned partial run on Groq gpt-oss-20b (daily token quota) is kept in `archive/` for transparency and is not reported.

## Repository layout

```
marag/            ingest.py  retriever.py  llm.py  agents.py  evaluate.py  demo.py  labels.py  config.py
data/             testset.json  devset.json  chunks.jsonl (generated)
figures/          architecture + result charts (scripts included)
results/          measured outputs (summary.json + per-question records)
samples/          readable demo runs (inputs/outputs)
report/           IEEE conference report (PDF)
slides/           presentation (PPTX)
```

## Corpus

REALM, DPR, RAG, FiD, Chain-of-Thought, ReAct, HyDE, FLARE, Lost in the Middle, RAGAs, Self-RAG, RAG survey, CRAG, MAIN-RAG
(arXiv IDs in `marag/ingest.py`). PDFs are not redistributed; `download_corpus.py` fetches them from arXiv.
