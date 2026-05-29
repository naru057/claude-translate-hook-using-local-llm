"""PostToolUse hook for Read: Korean file content -> English before Claude sees it."""
import sys
import io
import json
from pathlib import Path

sys.stdin = io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8")
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

sys.path.insert(0, str(Path(__file__).parent))
from translate_utils import is_korean, translate

_TRANSLATE_EXTENSIONS = {".md", ".txt", ".rst"}


def extract_text(tool_response) -> str:
    """Extract plain text from various tool_response shapes."""
    if isinstance(tool_response, str):
        return tool_response
    if isinstance(tool_response, dict):
        for key in ("content", "text", "output"):
            if key in tool_response:
                return str(tool_response[key])
    return str(tool_response)


def main():
    try:
        data = json.loads(sys.stdin.read())
    except Exception:
        sys.exit(0)

    if data.get("tool_name") != "Read":
        sys.exit(0)

    file_path = data.get("tool_input", {}).get("file_path", "")
    if Path(file_path).suffix.lower() not in _TRANSLATE_EXTENSIONS:
        sys.exit(0)

    tool_response = data.get("tool_response")
    raw_text = extract_text(tool_response)

    if not is_korean(raw_text):
        sys.exit(0)

    translated = translate(raw_text, to_english=True)
    if not translated:
        sys.exit(0)

    if isinstance(tool_response, str):
        data["tool_response"] = translated
    elif isinstance(tool_response, dict):
        for key in ("content", "text", "output"):
            if key in tool_response:
                tool_response[key] = translated
                break
        data["tool_response"] = tool_response
    else:
        data["tool_response"] = translated

    print(json.dumps(data, ensure_ascii=False))


if __name__ == "__main__":
    main()
