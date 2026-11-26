"""Central configuration. Override providers/models with environment variables
(or a local .env file, which is git-ignored). Never hard-code API keys.

The generator (all agents + baseline) and the evaluation grader can use different
providers, so the grader is a different model family than the system it grades.
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

# Provider presets: all use the OpenAI-compatible chat-completions API.
PROVIDERS = {
    "gemini": {"base_url": "https://generativelanguage.googleapis.com/v1beta/openai/", "key_env": "GEMINI_API_KEY",
               "model": "gemini-3.5-flash-lite"},
    "groq": {"base_url": "https://api.groq.com/openai/v1", "key_env": "GROQ_API_KEY",
             "model": "qwen/qwen3.8-27b"},
    "openai": {"base_url": None, "key_env": "OPENAI_API_KEY", "model": "gpt-4o-mini"},
}


def _endpoint(prefix: str, default_provider: str) -> dict:
    """prefix MARAG (generator) or MARAG_JUDGE (grader).
    <prefix>_PROVIDER, <prefix>_MODEL, <prefix>_KEY_ENV (name of the env var holding the key)."""
    provider = os.getenv(f"{prefix}_PROVIDER", default_provider)
    p = PROVIDERS[provider]
    key_env = os.getenv(f"{prefix}_KEY_ENV", p["key_env"])
    return {"provider": provider, "base_url": p["base_url"], "api_key": os.getenv(key_env, ""),
            "model": os.getenv(f"{prefix}_MODEL", p["model"])}


_gen = _endpoint("MARAG", "gemini")
_jud = _endpoint("MARAG_JUDGE", "groq")

CFG = {
    "paths": {
        "pdf_dir": str(ROOT / "data" / "pdfs"),
        "chunks": str(ROOT / "data" / "chunks.jsonl"),
        "index": str(ROOT / "data" / "index.npz"),
        "cache": str(ROOT / "data" / "llm_cache.sqlite"),
        "results": str(ROOT / "results"),
    },
    "chunking": {"size_words": 220, "overlap_words": 40},
    "retrieval": {
        "embed_model": "sentence-transformers/all-MiniLM-L6-v2",
        "top_k": 8,                # candidates judged by the multi-agent system
        "hybrid_alpha": 0.4,       # dense vs BM25 weight; chosen on the DEV set (tie with BM25-only, hybrid kept)
    },
    "agents": {
        "judge_bar_n": 0.0,        # MAIN-RAG adaptive judge bar: tau = mean - n * std
        "max_kept": 5,             # cap on passages after filtering (context budget); baseline uses top-5 too
        "max_feedback_rounds": 1,  # verifier -> planner re-retrieval loop
    },
    "llm": {
        **_gen,
        "judge": _jud,
        "judge_model": _jud["model"],
        "temperature": 0.0,
        "max_tokens": 1024,
        "reasoning_effort": os.getenv("MARAG_REASONING", "low"),   # only used for gpt-oss reasoning models
    },
}
