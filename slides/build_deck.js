// Builds slides/AI506_MultiAgent_RAG_Presentation.pptx from results/summary.json + slides/narrative.json
const pptxgen = require("pptxgenjs");
const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "..");
const S = JSON.parse(fs.readFileSync(path.join(ROOT, "results", "summary.json"), "utf8"));
const N = JSON.parse(fs.readFileSync(path.join(__dirname, "narrative.json"), "utf8"));

// ---- palette: "ink & amber" (scholarly ink navy dominant, amber accent, teal support)
const INK = "1B2A41", INK2 = "324A6D", AMBER = "E09F3E", TEAL = "2A7F7A", PAPER = "FFFFFF",
      MIST = "EEF2F7", GREY = "5F6B7A", DARK = "1A1A1A";
const HEAD = "Cambria", BODY = "Calibri";

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5
pres.author = "A. S. M. Nafisur Rahman";
pres.title = "Multi-Agent RAG Course Assistant";
pres.theme = { headFontFace: HEAD, bodyFontFace: BODY };

const W = 13.33, M = 0.6;
let slideNo = 0;
const pct = (v) => (v === null || v === undefined ? "–" : `${(v * 100).toFixed(1)}%`);
const f2 = (v) => (v === null || v === undefined ? "–" : v.toFixed(2));

function base(title, opts = {}) {
  const s = pres.addSlide();
  slideNo += 1;
  s.background = { color: opts.dark ? INK : PAPER };
  if (title) {
    s.addText(title, { x: M, y: 0.35, w: W - 2 * M, h: 0.8, fontFace: HEAD, fontSize: 32, bold: true,
      color: opts.dark ? PAPER : INK, margin: 0, isTextBox: true });
  }
  if (!opts.noFooter) {
    s.addText(`AI506 Midterm  |  Multi-Agent RAG  |  ${slideNo}`, { x: M, y: 7.02, w: W - 2 * M, h: 0.3,
      fontFace: BODY, fontSize: 10, color: opts.dark ? "AAB4C3" : GREY, align: "right", margin: 0, isTextBox: true });
  }
  return s;
}

function card(s, x, y, w, h, head, body, color = INK2, fill = MIST, size = 14) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, fill: { color: fill }, line: { color: fill }, rectRadius: 0.08 });
  s.addText(head, { x: x + 0.2, y: y + 0.12, w: w - 0.4, h: 0.45, fontFace: HEAD, fontSize: 17, bold: true, color, margin: 0, isTextBox: true });
  const items = Array.isArray(body) ? body : [body];
  s.addText(items.map((t, i) => ({ text: t, options: { bullet: Array.isArray(body), breakLine: i < items.length - 1, paraSpaceAfter: 5 } })),
    { x: x + 0.2, y: y + 0.6, w: w - 0.4, h: h - 0.72, fontFace: BODY, fontSize: size, color: DARK, valign: "top", margin: 0, isTextBox: true });
}

function badge(s, x, y, num, color = AMBER) {
  s.addShape(pres.shapes.OVAL, { x, y, w: 0.5, h: 0.5, fill: { color }, line: { color } });
  s.addText(String(num), { x, y, w: 0.5, h: 0.5, fontFace: HEAD, fontSize: 16, bold: true, color: PAPER, align: "center", valign: "middle", margin: 0, isTextBox: true });
}

// ============ 1. Title
{
  const s = base(null, { dark: true, noFooter: true });
  s.addText("AI506 Midterm Project  ·  MSc in Computer Science and Engineering", { x: M, y: 0.7, w: 11, h: 0.4, fontFace: BODY, fontSize: 16, color: AMBER, margin: 0, isTextBox: true });
  s.addText("MARAG-Scholar", { x: M, y: 1.7, w: 12, h: 1.0, fontFace: HEAD, fontSize: 54, bold: true, color: PAPER, margin: 0, isTextBox: true });
  s.addText("A Multi-Agent Retrieval-Augmented Generation Course Assistant inspired by MAIN-RAG", { x: M, y: 2.75, w: 11.5, h: 0.9, fontFace: HEAD, fontSize: 26, color: "D6DEEA", margin: 0, isTextBox: true });
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: M, y: 4.55, w: 6.2, h: 1.55, fill: { color: INK2 }, line: { color: INK2 }, rectRadius: 0.08 });
  s.addText([
    { text: "A. S. M. Nafisur Rahman", options: { bold: true, fontSize: 22, breakLine: true } },
    { text: "Student ID: 2025-1-96-008", options: { fontSize: 16, breakLine: true } },
    { text: "Individual project (group of one)", options: { fontSize: 14, color: "C9D3E2" } },
  ], { x: M + 0.3, y: 4.68, w: 5.7, h: 1.3, fontFace: BODY, color: PAPER, margin: 0, isTextBox: true, valign: "middle" });
  s.addText(N.github, { x: M, y: 6.5, w: 12, h: 0.4, fontFace: BODY, fontSize: 14, color: "AAB4C3", margin: 0, isTextBox: true });
}

// ============ 2. Problem and objectives
{
  const s = base("Problem and objectives");
  card(s, M, 1.45, 5.9, 2.5, "Application & users", [
    "Course assistant for MSc students studying RAG, dense retrieval and LLM reasoning",
    "Knowledge corpus: 14 peer-reviewed / arXiv papers (443 passages)",
    "Question types: factual, cross-paper comparison, unanswerable",
  ]);
  card(s, M, 4.15, 5.9, 2.6, "Problem", [
    "Plain RAG passes noisy retrieved passages straight to the LLM",
    "Noise → wrong or unsupported answers, weak citations",
    "Students need answers they can verify: paper + page",
  ], "B5442E");
  s.addText("Objectives", { x: 6.95, y: 1.45, w: 5.8, h: 0.5, fontFace: HEAD, fontSize: 20, bold: true, color: INK, margin: 0, isTextBox: true });
  const objs = ["Build a ≥3-agent RAG system adapted from MAIN-RAG's multi-agent filtering",
    "Every claim cited as [paper#passage, page]; abstain when evidence is missing",
    "Compare fairly with a single-agent RAG baseline on 40 test questions",
    "Measure quality (accuracy, faithfulness, citations) and cost (latency, tokens)"];
  objs.forEach((t, i) => {
    badge(s, 6.95, 2.1 + i * 1.15, i + 1, i % 2 ? TEAL : AMBER);
    s.addText(t, { x: 7.65, y: 2.03 + i * 1.15, w: 5.1, h: 0.95, fontFace: BODY, fontSize: 16, color: DARK, valign: "top", margin: 0, isTextBox: true });
  });
}

// ============ 3. Selected paper
{
  const s = base("Selected paper: MAIN-RAG (ACL 2025)");
  s.addText([
    { text: "C.-Y. Chang, Z. Jiang, V. Rakesh, M. Pan, C.-C. M. Yeh, G. Wang, M. Hu, Z. Xu, Y. Zheng, M. Das, N. Zou", options: { breakLine: true } },
    { text: "“MAIN-RAG: Multi-Agent Filtering Retrieval-Augmented Generation”, Proc. ACL 2025, pp. 2607–2622", options: { italic: true } },
  ], { x: M, y: 1.25, w: W - 2 * M, h: 0.75, fontFace: BODY, fontSize: 14, color: GREY, margin: 0, isTextBox: true });
  const steps = [["Agent-1 Predictor", "answers the query from each retrieved document → Doc-Q-A triplets"],
    ["Agent-2 Judge", "score = log P(\"Yes\") − log P(\"No\") per triplet"],
    ["Adaptive judge bar", "τq = mean score − n·σ; keep ≥ τq, order descending"],
    ["Agent-3 Final-Predictor", "answers from the filtered, ordered list"]];
  steps.forEach(([h, b], i) => {
    const x = M + i * 3.05;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 2.25, w: 2.85, h: 2.05, fill: { color: MIST }, line: { color: MIST }, rectRadius: 0.08 });
    badge(s, x + 0.15, 2.4, i + 1, INK2);
    s.addText(h, { x: x + 0.75, y: 2.4, w: 2.0, h: 0.55, fontFace: HEAD, fontSize: 15, bold: true, color: INK, margin: 0, valign: "middle", isTextBox: true });
    s.addText(b, { x: x + 0.15, y: 3.05, w: 2.55, h: 1.15, fontFace: BODY, fontSize: 14, color: DARK, margin: 0, valign: "top", isTextBox: true });
    if (i < 3) s.addText("→", { x: x + 2.83, y: 3.0, w: 0.25, h: 0.5, fontSize: 20, color: AMBER, bold: true, margin: 0, align: "center", isTextBox: true });
  });
  card(s, M, 4.6, 6.0, 2.2, "Contribution", [
    "Training-free noise filtering via inter-agent consensus",
    "Query-adaptive threshold; one hyperparameter (n)",
    "+2–11% accuracy over training-free RAG on 4 QA benchmarks (paper's reported result)",
  ], TEAL);
  card(s, 6.85, 4.6, 5.88, 2.2, "Limitations relevant to us", [
    "Needs token log-probs (not exposed by many hosted APIs)",
    "One Judge call per document → cost grows with k",
    "No answer verification or re-retrieval when evidence is missing",
  ], "B5442E");
}

// ============ 4. Inspiration: adopted / adapted / extended
{
  const s = base("How the paper shaped our design");
  const cols = [
    ["Adopted", INK2, ["Predictor → Judge → Final-Predictor roles", "Adaptive judge bar τ = μ − n·σ (n = 0, the paper's default)", "Descending order of kept passages", "Training-free, off-the-shelf LLM"]],
    ["Adapted (and why)", TEAL, ["Judge gives a 0–10 score: the hosted API has no log-probs", "Triplets judged in one batched call: fits free-tier rate limits", "Cap of 5 kept passages (context budget)", "Hybrid BM25 + MiniLM retriever instead of Contriever"]],
    ["Extended", AMBER, ["Query Planner: splits comparison questions into sub-queries", "Verifier: claim-level support check", "Feedback loop: one extra retrieval round", "Explicit abstention: INSUFFICIENT_EVIDENCE"]],
  ];
  cols.forEach(([h, c, items], i) => {
    const x = M + i * 4.1;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.45, w: 3.9, h: 4.6, fill: { color: MIST }, line: { color: MIST }, rectRadius: 0.08 });
    s.addShape(pres.shapes.OVAL, { x: x + 0.2, y: 1.62, w: 0.42, h: 0.42, fill: { color: c }, line: { color: c } });
    s.addText(h, { x: x + 0.75, y: 1.6, w: 3.0, h: 0.48, fontFace: HEAD, fontSize: 19, bold: true, color: INK, margin: 0, valign: "middle", isTextBox: true });
    s.addText(items.map((t, j) => ({ text: t, options: { bullet: true, breakLine: j < items.length - 1, paraSpaceAfter: 8 } })),
      { x: x + 0.2, y: 2.25, w: 3.5, h: 3.7, fontFace: BODY, fontSize: 15, color: DARK, valign: "top", margin: 0, isTextBox: true });
  });
  s.addText("Scope: a focused re-implementation of the filtering idea in a new domain (scholarly Q&A), not a reproduction of the paper's benchmarks.",
    { x: M, y: 6.25, w: W - 2 * M, h: 0.55, fontFace: BODY, fontSize: 14, italic: true, color: GREY, margin: 0, isTextBox: true });
}

// ============ 5. Architecture
{
  const s = base("System architecture: six agents on a shared blackboard");
  s.addImage({ path: path.join(ROOT, "figures", "architecture.png"), x: 0.75, y: 1.3, w: 11.8, h: 5.45 });
}

// ============ 6. Implementation
{
  const s = base("Implementation");
  const rows = [
    ["Corpus", "14 papers (REALM, DPR, RAG, FiD, CoT, ReAct, HyDE, FLARE, Lost-in-the-Middle, RAGAs, Self-RAG, CRAG, MAIN-RAG, RAG survey)"],
    ["Preparation", "pypdf → Unicode normalisation, de-hyphenation, references/appendices removed"],
    ["Chunking", "220-word windows, 40-word overlap → 443 chunks with page ranges"],
    ["Embeddings", "sentence-transformers all-MiniLM-L6-v2 (384-d, normalised, cosine)"],
    ["Retrieval", "hybrid: 0.4·dense + 0.6·BM25 (min-max fused, weight chosen on the dev set); per-sub-query RRF; top-8 candidates"],
    ["LLM", `${S._config.generator} (Google, free tier) for all agents and the baseline, temperature 0, JSON mode; grader ${S._config.judge} (Groq)`],
    ["Framework", "plain Python agents + typed-message blackboard (no agent framework); SQLite LLM cache"],
    ["Key settings", "judge bar n = 0 · max 5 kept passages · max 1 feedback round · JSON-mode outputs"],
  ];
  s.addTable(rows.map(([k, v], i) => [
    { text: k, options: { bold: true, color: INK, fill: { color: i % 2 ? PAPER : MIST } } },
    { text: v, options: { color: DARK, fill: { color: i % 2 ? PAPER : MIST } } }]),
    { x: M, y: 1.4, w: W - 2 * M, colW: [2.1, W - 2 * M - 2.1], fontFace: BODY, fontSize: 14, border: { type: "none" }, rowH: 0.6, valign: "middle", margin: [0.04, 0.12, 0.04, 0.12] });
}

// ============ 7. Evaluation setup
{
  const s = base("Evaluation setup");
  const stats = [["40", "test questions"], ["26 / 9 / 5", "factual / comparison / unanswerable"], ["6", "separate dev questions (tuning only)"]];
  stats.forEach(([n, l], i) => {
    const x = M + i * 4.1;
    s.addText(n, { x, y: 1.35, w: 3.9, h: 0.95, fontFace: HEAD, fontSize: 44, bold: true, color: i === 1 ? TEAL : AMBER, margin: 0, isTextBox: true });
    s.addText(l, { x, y: 2.28, w: 3.9, h: 0.45, fontFace: BODY, fontSize: 15, color: GREY, margin: 0, isTextBox: true });
  });
  card(s, M, 3.0, 6.0, 3.8, "Labels & comparability", [
    "Reference answer per question, written from the papers",
    "Relevant passages labeled by evidence patterns checked against the corpus text",
    `Baseline: same retriever, same LLM (${S._config.generator}), same answer prompt, top-5 passages`,
    "Same corpus, questions, temperature 0 for every system",
  ]);
  card(s, 6.85, 3.0, 5.88, 3.8, "Metrics", [
    "Accuracy: LLM-judge rubric 1 / 0.5 / 0; abstaining counts only on unanswerable questions",
    "Faithfulness: share of answer claims supported by the given passages (RAGAs-style)",
    "Context precision/recall, citation precision",
    `Efficiency: latency, LLM calls, tokens · grader: ${S._config.judge}`,
  ], TEAL);
}

// ============ 8. Results
{
  const s = base("Experimental results (40 test questions)");
  const order = [["baseline", "Single-agent baseline"], ["multiagent", "Full multi-agent"], ["ma_no_verifier", "MA w/o Verifier"], ["ma_no_judge", "MA w/o Predictor+Judge"]].filter(([k]) => S[k]);
  const head = ["System", "Accuracy", "Token F1", "Faithful.", "Ctx prec.", "Cite prec.", "Abstain (5)", "Latency", "Tokens", "Calls"];
  const rows = [head.map((h) => ({ text: h, options: { bold: true, color: PAPER, fill: { color: INK } } }))];
  order.forEach(([k, lab], i) => {
    const r = S[k]; const hl = k === "multiagent";
    const cell = (t) => ({ text: t, options: { bold: hl, color: DARK, fill: { color: hl ? "FCEFD9" : (i % 2 ? PAPER : MIST) } } });
    rows.push([cell(lab), cell(pct(r.accuracy_all)), cell(f2(r.token_f1)), cell(f2(r.faithfulness)), cell(f2(r.ctx_precision)),
      cell(f2(r.cite_precision)), cell(pct(r.abstain_unanswerable)), cell(`${r.latency_s.toFixed(1)} s`), cell(Math.round(r.tokens).toLocaleString("en-US")), cell(r.llm_calls.toFixed(1))]);
  });
  s.addTable(rows, { x: M, y: 1.35, w: W - 2 * M, colW: [2.75, 1.05, 1.0, 1.0, 1.0, 1.05, 1.2, 1.05, 1.0, 1.03], fontFace: BODY, fontSize: 13,
    border: { type: "solid", color: "D9DEE5", pt: 0.5 }, align: "center", valign: "middle", rowH: 0.48 });
  s.addImage({ path: path.join(ROOT, "figures", "results_cost.png"), x: M, y: 4.05, w: 7.0, h: 2.33 });
  card(s, 7.85, 4.05, 4.88, 2.75, "Headline", N.headline, AMBER, MIST, 14);
}

// ============ 9. Analysis
{
  const s = base("Analysis: what worked, what failed, at what cost");
  card(s, M, 1.4, 6.0, 2.75, `Success: ${N.success.id}`, N.success.points, TEAL, MIST, 13);
  card(s, 6.85, 1.4, 5.88, 2.75, `Failure: ${N.failure.id}`, N.failure.points, "B5442E", MIST, 13);
  card(s, M, 4.35, 6.0, 2.45, "Quality–cost trade-off", N.tradeoff, INK2, MIST, 14);
  card(s, 6.85, 4.35, 5.88, 2.45, "What the evidence supports", N.supports, INK2, MIST, 14);
}

// ============ 10. Demo plan
{
  const s = base("Live demonstration plan");
  s.addText(`  python -m marag.demo "${N.demo_query}" --baseline`, { x: M, y: 1.3, w: W - 2 * M, h: 0.75, fontFace: "Courier New", fontSize: 13, color: PAPER,
    fill: { color: INK }, margin: [0, 12, 0, 12], valign: "middle", isTextBox: true });
  const st = [["Planner", "sub-queries for the question"], ["Retriever", "8 fused candidates with scores"], ["Predictor", "per-passage answers (triplets)"],
    ["Judge", "0–10 scores, τ, kept passages"], ["Answerer", "answer with [doc#chunk, page] citations"], ["Verifier", "verdict; feedback loop or abstain"]];
  st.forEach(([h, b], i) => {
    const x = M + (i % 3) * 4.1, y = 2.25 + Math.floor(i / 3) * 1.45;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w: 3.9, h: 1.25, fill: { color: MIST }, line: { color: MIST }, rectRadius: 0.08 });
    badge(s, x + 0.18, y + 0.37, i + 1, i % 2 ? TEAL : AMBER);
    s.addText([{ text: h, options: { bold: true, fontFace: HEAD, fontSize: 17, color: INK, breakLine: true } }, { text: b, options: { fontSize: 14, color: DARK } }],
      { x: x + 0.85, y: y + 0.1, w: 2.95, h: 1.05, fontFace: BODY, margin: 0, valign: "middle", isTextBox: true });
  });
  card(s, M, 5.25, W - 2 * M, 1.55, "Also shown", [
    `Same query through the single-agent baseline, then an unanswerable question ("${N.demo_unanswerable}") → INSUFFICIENT_EVIDENCE`,
    `Observed limitation: ${N.demo_limitation}`,
  ], INK2, MIST, 14);
}

// ============ 11. Conclusions
{
  const s = base("Conclusions and contribution", { dark: true });
  s.addText(N.conclusions.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < N.conclusions.length - 1, paraSpaceAfter: 10 } })),
    { x: M, y: 1.45, w: 7.3, h: 4.3, fontFace: BODY, fontSize: 17, color: PAPER, valign: "top", margin: 0, isTextBox: true });
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 8.25, y: 1.45, w: 4.48, h: 4.3, fill: { color: INK2 }, line: { color: INK2 }, rectRadius: 0.08 });
  s.addText([
    { text: "Contribution", options: { bold: true, fontFace: HEAD, fontSize: 19, color: AMBER, breakLine: true } },
    { text: "A. S. M. Nafisur Rahman (100%): paper study, design, corpus and test set, all code, experiments, report and slides", options: { fontSize: 14, breakLine: true } },
    { text: " ", options: { fontSize: 8, breakLine: true } },
    { text: "Next steps", options: { bold: true, fontFace: HEAD, fontSize: 19, color: AMBER, breakLine: true } },
    ...N.next.map((t, i) => ({ text: t, options: { bullet: true, fontSize: 14, breakLine: i < N.next.length - 1 } })),
  ], { x: 8.5, y: 1.6, w: 4.0, h: 4.0, fontFace: BODY, color: PAPER, valign: "top", margin: 0, isTextBox: true });
  s.addText(`Code & results: ${N.github}`, { x: M, y: 6.2, w: W - 2 * M, h: 0.45, fontFace: BODY, fontSize: 15, color: "C9D3E2", margin: 0, isTextBox: true });
}

// ============ 12. References
{
  const s = base("References");
  const refs = [
    "C.-Y. Chang et al., “MAIN-RAG: Multi-Agent Filtering Retrieval-Augmented Generation,” ACL, 2025, pp. 2607–2622.",
    "P. Lewis et al., “Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks,” NeurIPS, 2020.",
    "S. Es, J. James, L. Espinosa-Anke, S. Schockaert, “RAGAs: Automated Evaluation of Retrieval Augmented Generation,” EACL Demos, 2024, pp. 150–158.",
    "A. Asai et al., “Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection,” ICLR, 2024.",
    "S.-Q. Yan et al., “Corrective Retrieval Augmented Generation,” arXiv:2401.15884, 2024.",
    "N. F. Liu et al., “Lost in the Middle: How Language Models Use Long Contexts,” TACL, vol. 12, 2024.",
    "V. Karpukhin et al., “Dense Passage Retrieval for Open-Domain Question Answering,” EMNLP, 2020.",
    "L. Gao et al., “Precise Zero-Shot Dense Retrieval without Relevance Labels (HyDE),” ACL, 2023.",
    "N. Reimers, I. Gurevych, “Sentence-BERT,” EMNLP, 2019 (all-MiniLM-L6-v2); S. Robertson, H. Zaragoza, “The Probabilistic Relevance Framework: BM25 and Beyond,” 2009.",
    "Corpus: 14 arXiv papers listed in the report; tools: Gemini API (gemini-3.5-flash-lite), Groq API (qwen3.8-27b grader), sentence-transformers, rank-bm25, pypdf.",
  ];
  s.addText(refs.map((t, i) => ({ text: `[${i + 1}]  ${t}`, options: { breakLine: i < refs.length - 1, paraSpaceAfter: 6 } })),
    { x: M, y: 1.35, w: W - 2 * M, h: 5.5, fontFace: BODY, fontSize: 13, color: DARK, valign: "top", margin: 0, isTextBox: true });
}

const NOTES = [
  "Introduce yourself and the project: a course assistant that answers questions about RAG papers with page citations, built as a multi-agent system inspired by MAIN-RAG. About 30 seconds.",
  "Users are MSc students. The problem: plain RAG passes noisy passages to the LLM, which leads to wrong answers or weak citations. Read out the four objectives briefly.",
  "MAIN-RAG in one breath: Predictor answers per document, Judge scores support, the adaptive bar keeps documents above the mean score, Final-Predictor answers. Mention the 2-11% gains are the paper's numbers, not ours. Then the three limitations that motivated our changes.",
  "Adopted: the three roles, the adaptive bar with n = 0, descending order. Adapted: verbalised scores because the free API has no log-probs, batched judging for rate limits. Extended: planner, verifier, feedback loop, abstention.",
  "Walk the diagram left to right: planner, retriever, predictor, judge, answerer, verifier, and the red feedback loop. Stress that agents only talk through typed messages on a blackboard, which is what the demo prints.",
  "Corpus of 14 papers, 443 chunks with page numbers. Hybrid retrieval, weight tuned on the dev set only. Gemini 3.5 Flash-Lite for every agent and the baseline; a different model family, Qwen, grades the answers.",
  "40 test questions of three types, 6 separate dev questions. Baseline uses the same retriever, LLM and answer prompt, so the only difference is the agents. Explain accuracy, faithfulness, precision metrics and cost measures.",
  "Main result: accuracy 76 to 84 percent, context precision more than doubles, citation precision up. Cost: about 3x latency, 5x tokens. Ablation row: without Predictor and Judge we fall back to baseline accuracy. 7 wins, 2 losses, p = 0.18, so not statistically significant.",
  "Success T30: the verifier detected missing evidence, the planner re-queried and the answer became correct. Failure T32: the judge under-scored the key REALM passage and the system abstained. Trade-off and what the evidence supports, including the faithfulness ceiling.",
  "Run the demo command live. Point out each agent message in order, the judge scores and threshold, the cited answer, then the baseline, then an unanswerable question that is correctly refused.",
  "Summarise the findings, the ablation and the main weakness. Individual project, so all contributions are mine. Point to the repository.",
  "References: the selected paper first, then the related work, the evaluation reference RAGAs, and the tools. Invite questions.",
];
pres.slides.forEach((sl, i) => { if (NOTES[i]) sl.addNotes(NOTES[i]); });
const out = path.join(__dirname, "AI506_MultiAgent_RAG_Presentation.pptx");
pres.writeFile({ fileName: out }).then(() => console.log("wrote", out));
