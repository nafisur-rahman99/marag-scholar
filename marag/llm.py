"""OpenAI-compatible LLM client with: on-disk response cache (reproducible reruns,
saves free-tier quota), retry with back-off on rate limits, and a per-query
usage tracker (LLM calls, prompt/completion tokens, latency)."""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import threading
import time
from dataclasses import dataclass, field

from openai import OpenAI, RateLimitError, APIStatusError, APIConnectionError

from .config import CFG


@dataclass
class Usage:
    calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    llm_seconds: float = 0.0          # measured API time of each call (stored with the cached response)
    chat_wall: float = 0.0            # time actually spent inside chat() in this run (cache hits, back-off)
    by_agent: dict = field(default_factory=dict)

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    def latency(self, wall: float) -> float:
        """End-to-end latency independent of cache hits and rate-limit sleeps:
        local compute time + originally measured API time of every LLM call."""
        return max(wall - self.chat_wall, 0.0) + self.llm_seconds

    def add(self, agent: str, pt: int, ct: int, secs: float):
        self.calls += 1
        self.prompt_tokens += pt
        self.completion_tokens += ct
        self.llm_seconds += secs
        a = self.by_agent.setdefault(agent, {"calls": 0, "tokens": 0})
        a["calls"] += 1
        a["tokens"] += pt + ct


class LLM:
    def __init__(self, endpoint: dict | None = None):
        """endpoint: dict(provider, base_url, api_key, model); default = generator endpoint."""
        c = endpoint or CFG["llm"]
        if not c["api_key"]:
            raise RuntimeError(f"No API key for provider '{c['provider']}'. Put it in marag/.env (see README).")
        # max_retries=0: we handle retries ourselves, outside the latency timer
        self.client = OpenAI(api_key=c["api_key"], base_url=c["base_url"], timeout=180, max_retries=0)
        self.model = c["model"]
        self._db = sqlite3.connect(CFG["paths"]["cache"], check_same_thread=False, timeout=60)
        self._db.execute("CREATE TABLE IF NOT EXISTS cache (k TEXT PRIMARY KEY, v TEXT)")
        self._lock = threading.Lock()

    def _key(self, messages, temperature, max_tokens, json_mode):
        raw = json.dumps([self.model, messages, temperature, max_tokens, json_mode], sort_keys=True)
        return hashlib.sha256(raw.encode()).hexdigest()

    def chat(self, messages: list[dict], usage: Usage | None = None, agent: str = "llm",
             temperature: float | None = None, max_tokens: int | None = None, json_mode: bool = False) -> str:
        temperature = CFG["llm"]["temperature"] if temperature is None else temperature
        max_tokens = max_tokens or CFG["llm"]["max_tokens"]
        key = self._key(messages, temperature, max_tokens, json_mode)
        t_enter = time.perf_counter()
        with self._lock:
            row = self._db.execute("SELECT v FROM cache WHERE k=?", (key,)).fetchone()
        if row:
            rec = json.loads(row[0])
        else:
            rec = self._call(messages, temperature, max_tokens, json_mode)
            with self._lock:
                self._db.execute("INSERT OR REPLACE INTO cache VALUES (?,?)", (key, json.dumps(rec)))
                self._db.commit()
        # Cached replays still report the originally measured cost/latency so that
        # efficiency numbers are identical between a fresh run and a rerun.
        if usage is not None:
            usage.add(agent, rec["pt"], rec["ct"], rec["secs"])
            usage.chat_wall += time.perf_counter() - t_enter
        return rec["text"]

    def _call(self, messages, temperature, max_tokens, json_mode) -> dict:
        kwargs = dict(model=self.model, messages=messages, temperature=temperature, max_tokens=max_tokens)
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        if "gpt-oss" in self.model:                       # reasoning model: keep hidden reasoning short
            kwargs["extra_body"] = {"reasoning_effort": CFG["llm"]["reasoning_effort"]}
        delay = 5.0
        errors = 0
        while errors < 12:          # rate-limit waits do not count as errors (free-tier quotas just need patience)
            try:
                t0 = time.perf_counter()
                r = self.client.chat.completions.create(**kwargs)
                secs = time.perf_counter() - t0
                u = r.usage
                return {"text": r.choices[0].message.content or "", "pt": u.prompt_tokens if u else 0,
                        "ct": u.completion_tokens if u else 0, "secs": round(secs, 3)}
            except RateLimitError as e:
                wait = _retry_after(e) or 15.0
                if "per day" in str(e) or "TPD" in str(e) or "RPD" in str(e):
                    print(f"  [daily quota] {str(e)[:160]} -- waiting {wait:.0f}s", flush=True)
                else:
                    print(f"  [rate limit] waiting {wait:.0f}s ...", flush=True)
                time.sleep(wait)
            except (APIConnectionError, APIStatusError) as e:
                errors += 1
                if isinstance(e, APIStatusError) and e.status_code < 500 and e.status_code != 413:
                    if json_mode and e.status_code == 400:   # model emitted invalid JSON: retry without strict mode
                        kwargs.pop("response_format", None)
                        continue
                    raise
                print(f"  [api error {getattr(e, 'status_code', '')}] retrying in {delay:.0f}s", flush=True)
                time.sleep(delay)
                delay = min(delay * 1.6, 90)
        raise RuntimeError("LLM call failed after retries")


def _retry_after(e) -> float | None:
    try:
        h = e.response.headers.get("retry-after")
        if h:
            return float(h) + 1
    except Exception:
        pass
    m = re.search(r"try again in (?:(\d+)h)?(?:(\d+)m)?(?:([\d.]+)s)?", str(e))
    if m and any(m.groups()):
        return int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + float(m.group(3) or 0) + 1
    return None


def parse_json(text: str) -> dict:
    """Lenient JSON extraction from an LLM reply."""
    text = text.strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.M).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.S)
        if m:
            try:
                return json.loads(m.group(0))
            except json.JSONDecodeError:
                pass
    return {}
