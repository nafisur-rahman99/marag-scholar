"""Builds report/AI506_MultiAgent_RAG_IEEE_Report.docx from results/summary.json + slides/narrative.json."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from ieee_docx import IEEEDoc  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
S = json.loads((ROOT / "results" / "summary.json").read_text())
N = json.loads((ROOT / "slides" / "narrative.json").read_text(encoding="utf-8"))
C = S["_config"]
B, M = S["baseline"], S["multiagent"]


def pct(v):
    return "–" if v is None else f"{100 * v:.1f}%"


def f2(v):
    return "–" if v is None else f"{v:.2f}"


doc = IEEEDoc()
doc.title_block(
    "MARAG-Scholar: A Multi-Agent Retrieval-Augmented Generation Course Assistant Inspired by MAIN-RAG",
    [("A. S. M. Nafisur Rahman", ["*MSc in Computer Science and Engineering*",
                                  "Student ID: 2025-1-96-008", f"GitHub: {N['github']}"])],
)

doc.abstract(N["abstract"],
             "retrieval-augmented generation, multi-agent systems, large language models, document filtering, "
             "question answering, evaluation")

# ------------------------------------------------------------------ I. Introduction
doc.section("Introduction")
doc.para("Large language models (LLMs) answer fluently but may produce outdated or fabricated statements. "
         "Retrieval-augmented generation (RAG) [1] grounds the answer in passages retrieved from an external corpus, "
         "yet the retriever is imperfect: irrelevant or partially relevant passages enter the prompt and can mislead "
         "the generator, and LLMs use information in the middle of a long context poorly [2]. In a study setting this "
         "matters twice: a student must be able to check every statement against the source paper and page.")
doc.para("This project builds a course assistant for an MSc module on RAG and LLM reasoning. Its users are students "
         "who ask (i) factual questions about one paper, (ii) comparison questions that need evidence from two papers, "
         "and (iii) questions the corpus cannot answer. The knowledge corpus consists of 14 research papers on retrieval "
         "and RAG. Following the multi-agent filtering idea of MAIN-RAG [3], we split the pipeline into cooperating LLM "
         "agents that judge, filter and order the retrieved evidence before answering, and we add a planner and a "
         "verifier with a feedback loop.")
doc.para("The objectives are: (O1) implement a RAG system with at least three agents with distinct responsibilities; "
         "(O2) give evidence-supported answers with passage-level citations and abstain when evidence is missing; "
         "(O3) compare the system with a conventional single-agent RAG baseline on a held-out test set with quality and "
         "efficiency metrics; and (O4) analyse successes, failures and the quality–cost trade-off honestly.")

# ------------------------------------------------------------------ II. Selected paper & related work
doc.section("Selected Paper and Related Work")
doc.subsection("MAIN-RAG")
doc.para("MAIN-RAG (Chang et al., ACL 2025) [3] is a training-free framework with three LLM agents. After retrieval, "
         "Agent-1 (Predictor) answers the query from each retrieved document separately, forming Document-Query-Answer "
         "triplets. Agent-2 (Judge) asks whether each document supports answering the query and converts the judgment "
         "into a score, the difference between the log-probabilities of the “Yes” and “No” tokens. An adaptive judge "
         "bar removes noise: the mean score of the query's candidates, optionally relaxed by n standard deviations,")
doc.equation("τq = mean(R) − n · σ(R),   keep di  if  ri ≥ τq", 1)
doc.para("and the kept documents are sorted in descending order, because LLMs attend best to the beginning of the "
         "input [2]. Agent-3 (Final-Predictor) answers from this list. With Mistral-7B and Llama-3-8B agents and "
         "Contriever retrieving up to 20 documents, the paper reports 2–11% accuracy gains over training-free RAG on "
         "TriviaQA, PopQA, ARC-Challenge and ASQA [3].")
doc.para("*Limitations relevant to this project.* The score needs token log-probabilities, which many hosted APIs do "
         "not expose; one Judge call per document makes cost grow linearly with the number of candidates; and the "
         "framework has no mechanism to verify the final answer or to retrieve again when the evidence is "
         "insufficient, so it cannot abstain explicitly.")
doc.subsection("Related Work")
doc.para("RAG [1] couples a DPR retriever [4] with a BART generator; REALM [5] trains the retriever during "
         "pre-training. Self-RAG [6] fine-tunes the LM to emit reflection tokens that critique retrieval and "
         "generation, while CRAG [7] trains a T5 retrieval evaluator that triggers corrective actions such as web search. "
         "Both require training, unlike MAIN-RAG and our system. HyDE [8] and query decomposition in ReAct [9] motivate "
         "our planner, and RAGAs [10] motivates our claim-level faithfulness metric. We adopt MAIN-RAG's training-free "
         "filtering and borrow the verify-then-correct idea of Self-RAG and CRAG without any training.")

# ------------------------------------------------------------------ III. Architecture & methodology
doc.section("System Architecture and Methodology")
doc.figure(ROOT / "figures" / "architecture.png",
           "System architecture. Blue agents are adopted from MAIN-RAG, yellow agents are our extensions, green is a "
           "non-LLM tool agent. The dashed arrow is the verifier feedback loop.", width_in=3.45)
doc.para("Fig. 1 shows the six agents. They communicate only through typed messages (sender, receiver, kind, payload) "
         "posted on a shared blackboard, which also serves as the trace shown in the demonstration.")
doc.bullets([
    "**Query Planner (LLM, extension).** Input: the question and optional verifier feedback. Output: question type and "
    "1–3 self-contained sub-queries; the original question is always kept. Comparison questions are split per paper.",
    "**Retriever (tool agent).** Runs hybrid retrieval for every sub-query and merges the rankings with reciprocal-rank "
    "fusion, returning eight candidates; in a feedback round it excludes passages already seen.",
    "**Predictor (LLM, MAIN-RAG Agent-1).** Answers the question from each candidate alone in at most 15 words "
    "(or “no answer”), producing Doc-Q-A triplets.",
    "**Judge (LLM, MAIN-RAG Agent-2).** Scores each triplet 0–10 for support, applies the adaptive bar (1) with n = 0 "
    "(the paper's default), drops zero scores, sorts by score and keeps at most five passages.",
    "**Answerer (LLM, MAIN-RAG Agent-3).** Answers only from the kept passages; every sentence must end with a tag "
    "such as [MAIN-RAG#18, p.6]. If the passages are insufficient it returns INSUFFICIENT_EVIDENCE.",
    "**Verifier (LLM, extension).** Checks every claim against the cited passages and returns supported, partial or "
    "unsupported with the missing information. If not supported, the missing information goes back to the planner "
    "for one extra retrieve–filter–answer round; if the final verdict is unsupported, the system abstains.",
])
doc.para("*Adaptations.* (a) Hosted free-tier models return no log-probabilities, so the Judge produces a verbalised "
         "0–10 score; the adaptive bar is applied to these scores unchanged. (b) To fit rate limits, all triplets of a "
         "query are predicted in one call and judged in one call, instead of one call per document. (c) Retrieval uses "
         "eight candidates rather than twenty. (d) The planner, the verifier, the feedback loop and explicit abstention "
         "extend the paper.")
doc.para("*Baseline.* The conventional single-agent RAG retrieves the top five passages for the raw question with the "
         "same hybrid retriever and calls the same LLM once with the same answer prompt and citation rules. The only "
         "difference from the multi-agent system is therefore the agents.")

# ------------------------------------------------------------------ IV. Implementation
doc.section("Implementation Details")
doc.para("*Corpus and preparation.* Fourteen open-access papers (REALM, DPR, RAG, FiD, Chain-of-Thought, ReAct, HyDE, "
         "FLARE, Lost in the Middle, RAGAs, Self-RAG, CRAG, MAIN-RAG and a RAG survey) were downloaded from arXiv. pypdf "
         "extracts page text, which is Unicode-normalised and de-hyphenated; arXiv stamps, the reference list and "
         "appendices are removed because bibliography text is retrieval noise. A 220-word sliding window with 40-word "
         "overlap yields 443 chunks, each storing paper, page range and chunk index for citation.")
doc.para("*Indexing and retrieval.* Chunks are embedded with all-MiniLM-L6-v2 (384-d, normalised) and indexed for "
         "cosine similarity, and a BM25 index is built over the same text. Scores are min-max normalised and fused as "
         f"{C['retrieval']['hybrid_alpha']}·dense + {1 - C['retrieval']['hybrid_alpha']:.1f}·BM25. The weight was chosen "
         "on the development set only (Recall@5 0.62 for 0.4 and for BM25 alone versus 0.35 for dense alone); the small "
         "dense model struggles with the technical vocabulary, so lexical matching carries much of the signal.")
doc.para(f"*Models and environment.* All agents and the baseline use Google {C['generator']} through its "
         "OpenAI-compatible API (free tier) with temperature 0 and JSON mode for structured outputs. The evaluation "
         f"grader is {C['judge']} served by Groq, a different model family, to avoid a model grading its own outputs. "
         "An earlier run with gpt-oss-20b on Groq was abandoned after 5 questions because its free quota of 200k tokens "
         "per day could not cover the experiment; those partial results are archived and not reported. The system is "
         "plain Python (about 1,000 lines, no agent framework) on a Windows 11 laptop CPU with Python 3.14. Every LLM "
         "response is cached in SQLite with its measured latency and token usage, so reruns are reproducible and report "
         "the same costs. The SDK's automatic retries are disabled so that rate-limit waits are not counted as latency.")

doc.para("*Prompt design.* Each agent has a short, role-specific prompt that requests JSON. The Predictor is told to "
         "answer from each passage alone in at most 15 words or to say “no answer”, which mirrors MAIN-RAG's per-document "
         "prediction. The Judge acts as a “strict relevance judge” with an explicit scale (10 = directly answers, 5 = "
         "related background only, 0 = irrelevant), so that background passages fall below the mean-based bar. The "
         "Answerer's system prompt forbids knowledge outside the passages, requires the exact citation tag after every "
         "factual sentence and limits answers to four sentences; any leftover “[P2]”-style reference is mapped back to its "
         "tag. The Verifier counts a claim as supported only if the cited passage states it, and must name the missing "
         "information, which becomes the Planner's feedback. These prompts were tuned only on the six development "
         "questions; for example, an early version cut passages to 170 words for the Predictor, which hid the relevant "
         "sentence of a development question and was removed.")
doc.para("*Reproducibility.* The repository contains a script that downloads the corpus from arXiv, the ingestion and "
         "indexing scripts, the test and development sets with their evidence patterns, and one evaluation command that "
         "writes per-question records (answer, context, agent trace, metrics) and a summary file. Because responses are "
         "cached, the reported tables can be regenerated without API calls, and the report and slides are produced by "
         "scripts that read the summary file, so every number in this paper comes from the measured records.")

# ------------------------------------------------------------------ V. Experimental setup
doc.section("Experimental Setup")
doc.para("*Test set.* We wrote 40 questions from the papers: 26 factual (one paper), 9 comparison (two papers) and "
         "5 unanswerable (e.g., an unreported benchmark score). Each answerable question has a reference answer and, for "
         "every gold paper, evidence patterns that were checked against the corpus; a chunk is a labeled relevant "
         "passage if it comes from a gold paper and matches a pattern. Six further development questions were the only "
         "data used to tune prompts and the fusion weight; the test questions were never used for tuning.")
doc.para("*Systems.* Baseline; full multi-agent system; MA without Verifier (the first-round draft answer of the full "
         "run, i.e., the system with the Verifier and feedback loop removed); and MA without Predictor and Judge (planner "
         "and retriever pass the top five fused candidates directly to the Answerer, with the Verifier kept).")
doc.table("Test set composition",
          ["Type", "n", "Example question"],
          [["Factual", "26", "What training trick does DPR use to obtain negatives efficiently?"],
           ["Comparison", "9", "How do CRAG and MAIN-RAG differ in judging document relevance?"],
           ["Unanswerable", "5", "Which vector database does the RAGAs paper recommend?"],
           ["Dev (tuning only)", "6", "What is the null document in REALM used for?"]],
          [0.85, 0.3, 2.25])
doc.para("*Metrics.* (1) Accuracy: the grader compares the answer with the reference using a rubric (1 = key facts, "
         "0.5 = partial, 0 = wrong). Abstaining scores 0 on answerable and 1 on unanswerable questions; accuracy is "
         "averaged over all 40 questions. (2) Token F1 against the reference (answerable questions). (3) Faithfulness, "
         "as in RAGAs [10]: the grader splits the answer into atomic claims and marks each as supported or not by the "
         "passages the generator received; the score is the supported fraction, averaged over non-abstained answers. "
         "(4) Context precision and recall of the generator's passages against the labeled passages, and citation "
         "precision, the share of cited passages that are labeled relevant. (5) Efficiency: end-to-end latency per "
         "query (local compute plus measured API time), LLM calls and tokens. The grader runs at temperature 0, and "
         "we checked a sample of its judgments manually (Section VI-C).")

# ------------------------------------------------------------------ VI. Results
doc.section("Results and Discussion")
doc.subsection("Main Comparison")
order = [("baseline", "Single-agent baseline"), ("multiagent", "Full multi-agent"),
         ("ma_no_verifier", "MA w/o Verifier"), ("ma_no_judge", "MA w/o Pred.+Judge")]
order = [(k, lab) for k, lab in order if k in S]
rows = [[lab, pct(S[k]["accuracy_all"]), f2(S[k]["token_f1"]), f2(S[k]["faithfulness"]),
         pct(S[k]["abstain_unanswerable"])] for k, lab in order]
doc.table("Answer quality on the 40-question test set",
          ["System", "Acc.", "F1", "Faith.", "Abst."], rows, [1.25, 0.55, 0.5, 0.55, 0.55], bold_rows=(1,))
rows = [[lab, f2(S[k]["ctx_precision"]), f2(S[k]["ctx_recall"]), f2(S[k]["cite_precision"]),
         f"{S[k]['latency_s']:.1f}", f"{S[k]['llm_calls']:.1f}", f"{S[k]['tokens']:,.0f}"] for k, lab in order]
doc.table("Evidence quality and efficiency (mean per query)",
          ["System", "C.Pr", "C.Re", "Cite", "Lat. s", "Calls", "Tokens"], rows,
          [1.0, 0.4, 0.42, 0.38, 0.45, 0.38, 0.5], bold_rows=(1,))
for ptxt in N["results_paragraphs"][:2]:
    doc.para(ptxt)
cat_rows = []
for k, lab in order:
    r = S[k]
    cat_rows.append([lab, pct(r["accuracy_factual"]), pct(r["accuracy_comparison"]), pct(r["abstain_unanswerable"]),
                     pct(r["false_abstain_rate"])])
doc.table("Accuracy by question type and false abstentions",
          ["System", "Fact. (26)", "Comp. (9)", "Unans. (5)", "False abst."], cat_rows,
          [1.2, 0.55, 0.55, 0.55, 0.55], bold_rows=(1,))
for ptxt in N["results_paragraphs"][2:]:
    doc.para(ptxt)
doc.figure(ROOT / "figures" / "results_quality.png",
           "Quality metrics of the four configurations (accuracy over all 40 questions; abstention over the 5 "
           "unanswerable questions).", width_in=3.45)
doc.subsection("Ablation")
for ptxt in N["ablation_paragraphs"]:
    doc.para(ptxt)
doc.subsection("Examples and Grader Check")
for ptxt in N["example_paragraphs"][:1]:
    doc.para(ptxt)
doc.table("Agent message trace for test question T30 (abridged)",
          ["#", "Message", "Content"],
          [[str(i + 1), a, b] for i, (a, b) in enumerate(N["t30_trace"])],
          [0.27, 1.0, 2.13], size=7)
for ptxt in N["example_paragraphs"][1:]:
    doc.para(ptxt)
doc.subsection("Quality–Cost Trade-off")
doc.figure(ROOT / "figures" / "results_cost.png",
           "Mean end-to-end latency and tokens per query for each configuration.", width_in=3.45)
doc.table("Cost per query of the full system by agent (mean over 40)",
          ["Agent", "Calls", "Tokens", "Share"],
          [[a, f"{v['calls']:.2f}", f"{v['tokens']:,.0f}", f"{100 * v['share']:.1f}%"] for a, v in N["agent_cost"].items()],
          [1.2, 0.6, 0.7, 0.6])
for ptxt in N["tradeoff_paragraphs"]:
    doc.para(ptxt)

# ------------------------------------------------------------------ VII. Limitations
doc.section("Limitations")
doc.bullets(N["limitations"])

# ------------------------------------------------------------------ VIII. Conclusion
doc.section("Conclusion")
for ptxt in N["conclusion_paragraphs"]:
    doc.para(ptxt)
doc.para("*Contribution and code.* This is an individual project: A. S. M. Nafisur Rahman (2025-1-96-008) carried "
         "out the paper study, design, corpus and test-set construction, implementation, experiments, report and "
         f"slides. Code, data, evaluation scripts and measured results: {N['github']}.")

doc.references([
    "P. Lewis et al., “Retrieval-augmented generation for knowledge-intensive NLP tasks,” in *Proc. NeurIPS*, 2020, pp. 9459–9474.",
    "N. F. Liu et al., “Lost in the middle: How language models use long contexts,” *Trans. ACL*, vol. 12, pp. 157–173, 2024.",
    "C.-Y. Chang et al., “MAIN-RAG: Multi-agent filtering retrieval-augmented generation,” in *Proc. ACL*, 2025, pp. 2607–2622.",
    "V. Karpukhin et al., “Dense passage retrieval for open-domain question answering,” in *Proc. EMNLP*, 2020, pp. 6769–6781.",
    "K. Guu, K. Lee, Z. Tung, P. Pasupat, and M.-W. Chang, “REALM: Retrieval-augmented language model pre-training,” in *Proc. ICML*, 2020.",
    "A. Asai, Z. Wu, Y. Wang, A. Sil, and H. Hajishirzi, “Self-RAG: Learning to retrieve, generate, and critique through self-reflection,” in *Proc. ICLR*, 2024.",
    "S.-Q. Yan, J.-C. Gu, Y. Zhu, and Z.-H. Ling, “Corrective retrieval augmented generation,” arXiv:2401.15884, 2024.",
    "L. Gao, X. Ma, J. Lin, and J. Callan, “Precise zero-shot dense retrieval without relevance labels,” in *Proc. ACL*, 2023, pp. 1762–1777.",
    "S. Yao et al., “ReAct: Synergizing reasoning and acting in language models,” in *Proc. ICLR*, 2023.",
    "S. Es, J. James, L. Espinosa-Anke, and S. Schockaert, “RAGAs: Automated evaluation of retrieval augmented generation,” in *Proc. EACL: System Demonstrations*, 2024, pp. 150–158.",
    "N. Reimers and I. Gurevych, “Sentence-BERT: Sentence embeddings using Siamese BERT-networks,” in *Proc. EMNLP-IJCNLP*, 2019, pp. 3982–3992.",
    "S. Robertson and H. Zaragoza, “The probabilistic relevance framework: BM25 and beyond,” *Found. Trends Inf. Retr.*, vol. 3, no. 4, pp. 333–389, 2009.",
])

out = ROOT / "report" / "AI506_MultiAgent_RAG_IEEE_Report.docx"
doc.save(out)
print("wrote", out)
