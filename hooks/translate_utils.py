"""Shared utilities for translate hooks."""
import re
import json
import sys
import urllib.request
import urllib.error
from pathlib import Path

_CONFIG_PATH = Path(__file__).parent / "config.json"

def _load_config():
    if _CONFIG_PATH.exists():
        return json.loads(_CONFIG_PATH.read_text(encoding="utf-8"))
    return {}

_cfg = _load_config()
LM_STUDIO_URL = _cfg.get("lm_studio_url", "http://localhost:1234/v1")
TIMEOUT = _cfg.get("timeout", 120)
_model_override = _cfg.get("model")

_cached_model = None

def get_model():
    global _cached_model
    if _model_override:
        return _model_override
    if _cached_model:
        return _cached_model
    try:
        req = urllib.request.Request(f"{LM_STUDIO_URL}/models")
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            models = data.get("data", [])
            if models:
                _cached_model = models[0]["id"]
                return _cached_model
    except Exception:
        pass
    return "local-model"


def is_korean(text: str) -> bool:
    if not text or len(text.strip()) < 5:
        return False
    hangul = len(re.findall(r"[가-힣ᄀ-ᇿ㄰-㆏]", text))
    non_space = len(re.sub(r"\s", "", text))
    return non_space > 10 and hangul / non_space > 0.1


def is_english(text: str) -> bool:
    if not text or len(text.strip()) < 20:
        return False
    hangul = len(re.findall(r"[가-힣]", text))
    if hangul > 5:
        return False
    letters = len(re.findall(r"[a-zA-Z]", text))
    non_space = len(re.sub(r"\s", "", text))
    return non_space > 0 and letters / non_space > 0.25


def translate(text: str, to_english: bool = True) -> str | None:
    model = get_model()
    if to_english:
        system = (
            "You are a professional translator. "
            "Translate the following Korean text to English. "
            "Preserve markdown formatting, code blocks, and technical terms exactly. "
            "Output only the translation, nothing else."
        )
    else:
        system = (
            "You are a professional translator. "
            "Translate the following English text to Korean. "
            "Preserve markdown formatting, code blocks, and technical terms exactly. "
            "Output only the translation, nothing else."
        )

    payload = json.dumps({
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": text},
        ],
        "temperature": 0.1,
        "max_tokens": 8192,
    }).encode("utf-8")

    req = urllib.request.Request(
        f"{LM_STUDIO_URL}/chat/completions",
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            result = json.loads(resp.read().decode("utf-8"))
            return result["choices"][0]["message"]["content"].strip()
    except Exception as e:
        print(f"[translate_utils] translation failed: {e}", file=sys.stderr)
        return None
