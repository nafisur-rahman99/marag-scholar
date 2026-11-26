"""Draws the system architecture figure (figures/architecture.png)."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

fig, ax = plt.subplots(figsize=(12, 5.6), dpi=200)
ax.set_xlim(0, 120); ax.set_ylim(0, 60); ax.axis("off")

AG = "#DCE9F7"; AGE = "#1F4E79"; TOOL = "#E8F3E3"; TOOLE = "#38761D"; IO = "#F2F2F2"; IOE = "#555555"; NEW = "#FFF2CC"; NEWE = "#B7791F"

def box(x, y, w, h, title, sub, fc, ec):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.2", fc=fc, ec=ec, lw=1.6))
    ax.text(x + w / 2, y + h - 2.3, title, ha="center", va="top", fontsize=10.5, weight="bold", color=ec)
    ax.text(x + w / 2, y + h - 6.0, sub, ha="center", va="top", fontsize=8.2, color="#222222", linespacing=1.25)

def arrow(x1, y1, x2, y2, label="", color="#333333", ls="-", rad=0.0, lx=0, ly=0):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=13, color=color, lw=1.4,
                                 linestyle=ls, connectionstyle=f"arc3,rad={rad}"))
    if label:
        ax.text((x1 + x2) / 2 + lx, (y1 + y2) / 2 + ly, label, ha="center", va="center", fontsize=7.6,
                color=color, style="italic", bbox=dict(fc="white", ec="none", pad=0.6))

# Row 1 (top): question -> planner -> retriever -> predictor
box(1, 38, 15, 13, "Student", "question\n(course Q&A)", IO, IOE)
box(22, 38, 19, 13, "1. Query Planner", "LLM: classify question,\ndecompose into 1-3\nsub-queries", NEW, NEWE)
box(47, 38, 19, 13, "2. Retriever", "tool agent: hybrid\nBM25 + MiniLM per query,\nRRF fusion -> top-8", TOOL, TOOLE)
box(72, 38, 21, 13, "3. Predictor", "MAIN-RAG Agent-1:\nanswer from EACH passage\n-> Doc-Q-A triplets", AG, AGE)
box(99, 38, 20, 13, "Corpus / Index", "14 papers -> 443 chunks\n(220 words, 40 overlap)\npage provenance", IO, IOE)

# Row 2 (bottom): judge -> answerer -> verifier -> output
box(72, 13, 21, 15, "4. Judge", "MAIN-RAG Agent-2:\nscore 0-10 per triplet;\nadaptive bar tau = mu - n*sigma;\nkeep >= tau, sort desc.", AG, AGE)
box(47, 13, 19, 15, "5. Answerer", "MAIN-RAG Agent-3:\nanswer ONLY from kept\npassages, cite\n[doc#chunk, page]", AG, AGE)
box(22, 13, 19, 15, "6. Verifier", "LLM: check every claim\nagainst cited passages\nsupported / partial /\nunsupported", NEW, NEWE)
box(1, 13, 15, 15, "Answer", "cited answer\nor INSUFFICIENT_\nEVIDENCE\n(abstain)", IO, IOE)

arrow(16, 44.5, 22, 44.5)
arrow(41, 44.5, 47, 44.5, "sub-queries", ly=3.6)
arrow(66, 44.5, 72, 44.5, "candidates", ly=3.6)
arrow(109, 51.6, 56.5, 51.6, "retrieve passages", color=TOOLE, rad=0.22, ly=6.2)
ax.text(86, 34.6, "", fontsize=7)
arrow(82.5, 38, 82.5, 28.4, "triplets", lx=4.5)
arrow(72, 20.5, 66, 20.5)
ax.text(69, 24.5, "filtered,\nordered", ha="center", va="center", fontsize=7.6, style="italic", color="#333333")
arrow(47, 20.5, 41, 20.5, "draft", ly=3.6)
arrow(22, 20.5, 16, 20.5, "supported", ly=3.6)
# feedback loop
arrow(31.5, 28.4, 31.5, 37.6, "feedback: missing info\n(max 1 extra round)", color="#C00000", ls="--", lx=-0.2)

ax.text(60, 6.5, "Shared blackboard: every hand-off is a typed message (sender, receiver, kind, payload) logged for the demo trace;"
        "\nthe single-agent baseline = Retriever(top-5, raw question) -> one answer call with the same prompt and LLM.",
        ha="center", va="center", fontsize=8.2, color="#333333")
lg = [(AG, AGE, "adopted from MAIN-RAG"), (NEW, NEWE, "our extension"), (TOOL, TOOLE, "non-LLM tool agent")]
for i, (fc, ec, t) in enumerate(lg):
    ax.add_patch(FancyBboxPatch((3 + i * 26, 1), 3, 2, boxstyle="round,pad=0.2", fc=fc, ec=ec))
    ax.text(7.5 + i * 26, 2, t, va="center", fontsize=8.2)
plt.tight_layout()
plt.savefig("figures/architecture.png", bbox_inches="tight", facecolor="white")
print("saved")
