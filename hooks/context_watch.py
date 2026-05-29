"""Stop hook: warn when Claude session context exceeds threshold.

Reads actual token usage from the transcript's assistant event usage field
(input_tokens + output_tokens from the Anthropic API response).
"""
import sys
import io
import json
from pathlib import Path

sys.stdin = io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8")
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

_CFG_PATH = Path(__file__).parent / "config.json"

def _load_cfg():
    if _CFG_PATH.exists():
        return json.loads(_CFG_PATH.read_text(encoding="utf-8"))
    return {}

_cfg = _load_cfg()
MAX_TOKENS = _cfg.get("context_max_tokens", 200000)
WARN_PCT = _cfg.get("context_warn_threshold_pct", 50)
WARN_TOKENS = int(MAX_TOKENS * WARN_PCT / 100)


def _get_last_usage(transcript_path: str) -> dict | None:
    """Return the usage dict from the last assistant event in the transcript."""
    path = Path(transcript_path)
    if not path.exists():
        return None

    last_usage = None
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except Exception:
            continue

        if event.get("type") != "assistant":
            continue

        # usage can be at the top level or inside message
        usage = event.get("usage") or event.get("message", {}).get("usage")
        if usage and "input_tokens" in usage:
            last_usage = usage

    return last_usage


def main():
    try:
        data = json.loads(sys.stdin.read())
    except Exception:
        sys.exit(0)

    if data.get("stop_hook_active"):
        sys.exit(0)

    transcript_path = data.get("transcript_path", "")
    if not transcript_path:
        sys.exit(0)

    try:
        usage = _get_last_usage(transcript_path)
    except Exception:
        sys.exit(0)

    if not usage:
        sys.exit(0)

    input_tokens = usage.get("input_tokens", 0)
    output_tokens = usage.get("output_tokens", 0)
    cache_read = usage.get("cache_read_input_tokens", 0)
    cache_write = usage.get("cache_creation_input_tokens", 0)
    total = input_tokens + output_tokens + cache_read + cache_write

    if total < WARN_TOKENS:
        sys.exit(0)

    pct = min(int(total / MAX_TOKENS * 100), 100)
    bar = "─" * 60

    if pct >= 80:
        level = "위험"
    elif pct >= 60:
        level = "주의"
    else:
        level = "알림"

    print(f"\n{bar}")
    print(f"[컨텍스트 {level}] {total:,} / {MAX_TOKENS:,} 토큰 ({pct}%)")
    if cache_read or cache_write:
        print(f"  입력 {input_tokens:,}  출력 {output_tokens:,}  캐시읽기 {cache_read:,}  캐시쓰기 {cache_write:,}")
    else:
        print(f"  입력 {input_tokens:,}  출력 {output_tokens:,}")
    print(f"/compact 명령어로 컨텍스트를 압축하세요.")
    print(bar)


if __name__ == "__main__":
    main()
