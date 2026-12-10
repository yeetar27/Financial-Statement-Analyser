"""
ai_summary.py - OPTIONAL plain-English commentary written by an AI model via OpenRouter.

The app works fully without this. It only turns on if you set OPENROUTER_API_KEY
(in your environment or in a .env file; see .env.example). The key is NEVER written in the code.

What is sent to the AI: only the numbers the app already calculated (build_facts), never
raw guesses. The AI is told to comment only on those numbers and to give no buy/sell advice.
"""
from __future__ import annotations

import json
import os
from typing import Optional, Tuple

import requests

try:  # optional: read a .env file if python-dotenv is installed
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:  # pragma: no cover
    pass

API_URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_MODEL = "openai/gpt-4o-mini"   # change with OPENROUTER_MODEL in .env

SYSTEM_PROMPT = (
    "You are a friendly accounting tutor writing for a complete beginner. You will receive a JSON object of "
    "financial figures that were ALREADY calculated by a program. Write a short summary (150-200 words, 2-3 short "
    "paragraphs, no headings) in plain English.\n"
    "STRICT RULES:\n"
    "1. Comment ONLY on the numbers in the JSON. Never invent figures, facts about the company, news or forecasts.\n"
    "2. If a value is null/N/A, say it could not be calculated. Do not guess it.\n"
    "3. NEVER give buy/sell/hold advice or price predictions, and never say whether the stock is a good investment.\n"
    "4. Explain what the key numbers mean in simple terms, point out the main strengths and the main concerns, "
    "and pay special attention to whether profit is backed by cash.\n"
    "5. Mention that scores such as Beneish and Altman are statistical indicators, not proof, and are unsuitable "
    "for banks/insurers when 'is_financial_company' is true.\n"
    "6. End with one sentence: 'This is educational commentary, not financial advice.'"
)


def get_api_key() -> Optional[str]:
    key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not key:  # Streamlit Cloud "Secrets" (also works if they are not exported as environment variables)
        try:
            import streamlit as st
            key = str(st.secrets.get("OPENROUTER_API_KEY", "")).strip()
        except Exception:  # no secrets file / not running in Streamlit
            key = ""
    return key or None


def build_facts(a) -> dict:
    """The exact numbers we send to the AI (rounded, with N/A as null)."""
    from analysis import latest_numbers  # local import avoids a circular import

    def r(v, d=3):
        return None if v is None else round(float(v), d)

    nums = {label: {"value": r(v), "unit": unit, "status": status}
            for label, (v, unit, status) in latest_numbers(a).items()}
    return {
        "company": a.data.name, "ticker": a.data.ticker, "sector": a.data.sector,
        "currency": a.data.currency, "latest_fiscal_year": int(a.year),
        "is_financial_company": bool(a.is_financial),
        "latest_year_numbers (ratios are fractions: 0.25 = 25%)": nums,
        "trust_snapshot": {k: {"status": s, "reason": why} for k, (s, why) in a.snapshot.items()},
        "earnings_quality_checks": [{"check": c.name, "status": c.status, "detail": c.detail} for c in a.checks],
        "strengths_found": a.strengths[:6],
        "warnings_found": [t for _, t in a.warnings[:8]],
    }


def _ask(key: str, max_tokens: int):
    """One request to OpenRouter. Returns (status_code, parsed_json_or_None, raw_text)."""
    payload = {
        "model": os.getenv("OPENROUTER_MODEL", "").strip() or DEFAULT_MODEL,
        "temperature": 0.3,
        "max_tokens": max_tokens,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": "FACTS (JSON):\n" + json.dumps(_FACTS, indent=1)},
        ],
    }
    resp = requests.post(API_URL, json=payload, timeout=90,
                         headers={"Authorization": f"Bearer {key}", "X-Title": "Financial Statement Analyser"})
    try:
        data = resp.json()
    except ValueError:
        data = None
    return resp.status_code, data, str(getattr(resp, "text", ""))


def _extract_text(data) -> str:
    """Pull the reply text out of an OpenRouter response. Some models return null or a list instead of a string."""
    try:
        content = data["choices"][0]["message"].get("content")
    except (KeyError, IndexError, TypeError, AttributeError):
        return ""
    if isinstance(content, list):  # list of parts: [{"type": "text", "text": "..."}]
        content = "".join(p.get("text", "") for p in content if isinstance(p, dict))
    return content.strip() if isinstance(content, str) else ""


_FACTS: dict = {}


def generate_summary(a) -> Tuple[bool, str]:
    """Returns (success, text). On failure the text is a friendly error message. Never raises."""
    key = get_api_key()
    if not key:
        return False, "No OPENROUTER_API_KEY found. Add it to a .env file to enable AI commentary (see README)."
    global _FACTS
    try:
        _FACTS = build_facts(a)
        text = ""
        for max_tokens in (700, 1800):  # a second, longer try helps "thinking" models that use up the first budget
            status, data, raw = _ask(key, max_tokens)
            if status == 401:
                return False, "OpenRouter rejected the API key (401). Check OPENROUTER_API_KEY."
            if status == 402:
                return False, "The OpenRouter account has no credit left for this model (402). Add credit or use a ':free' model."
            if status == 429:
                return False, "The AI model is busy or the free limit was reached (429). Wait a minute and try again."
            if status == 404:
                return False, "OpenRouter does not know this model name (404). Check OPENROUTER_MODEL."
            if status != 200:
                return False, f"OpenRouter returned an error ({status}): {raw[:200]}"
            text = _extract_text(data)
            if text:
                return True, text
        return False, ("The AI model sent back an empty reply. Try again, or choose a different model in OPENROUTER_MODEL.")
    except requests.RequestException as exc:
        return False, f"Could not reach OpenRouter: {exc}"
    except Exception as exc:  # last safety net so the page never crashes
        return False, f"The AI summary could not be created ({type(exc).__name__}). Try again in a moment."
