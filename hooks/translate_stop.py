"""Stop hook: translate Claude's English response to Korean and display it."""
import sys
import io
import json
from pathlib import Path

sys.stdin = io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8")
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

sys.path.insert(0, str(Path(__file__).parent))
from translate_utils import is_english, translate


def extract_last_assistant_text(transcript_path: str) -> str | None:
    """Read the JSONL transcript and return the last assistant message text."""
    path = Path(transcript_path)
    if not path.exists():
        return None

    lines = path.read_text(encoding="utf-8").splitlines()

    for line in reversed(lines):
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue

        event_type = event.get("type", "")
        if event_type != "assistant":
            continue

        message = event.get("message", {})
        content = message.get("content", "")

        if isinstance(content, list):
            parts = [
                item.get("text", "")
                for item in content
                if isinstance(item, dict) and item.get("type") == "text"
            ]
            content = "\n".join(parts)

        text = str(content).strip()
        if text:
            return text

    return None


def main():
    try:
        data = json.loads(sys.stdin.read())
    except Exception:
        sys.exit(0)

    # Prevent recursive hook invocation
    if data.get("stop_hook_active"):
        sys.exit(0)

    transcript_path = data.get("transcript_path", "")
    if not transcript_path:
        sys.exit(0)

    try:
        last_text = extract_last_assistant_text(transcript_path)
    except Exception as e:
        print(f"[translate_stop] transcript read error: {e}", file=sys.stderr)
        sys.exit(0)

    if not last_text or not is_english(last_text):
        sys.exit(0)

    translated = translate(last_text, to_english=False)
    if not translated:
        sys.exit(0)

    bar = "─" * 60
    print(f"\n{bar}")
    print("한국어 번역")
    print(bar)
    print(translated)


if __name__ == "__main__":
    main()
