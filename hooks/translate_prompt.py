"""UserPromptSubmit hook: Korean prompt -> English before sending to Claude."""
import sys
import io
import json
from pathlib import Path

sys.stdin = io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8")
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

sys.path.insert(0, str(Path(__file__).parent))
from translate_utils import is_korean, translate


def main():
    try:
        data = json.loads(sys.stdin.read())
    except Exception:
        sys.exit(0)

    prompt = data.get("prompt", "")
    if not prompt or not is_korean(prompt):
        sys.exit(0)

    translated = translate(prompt, to_english=True)
    if not translated:
        sys.exit(0)

    data["prompt"] = translated
    print(json.dumps(data, ensure_ascii=False))


if __name__ == "__main__":
    main()
