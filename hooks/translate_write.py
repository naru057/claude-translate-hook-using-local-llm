"""PostToolUse hook for Write/Edit: create a Korean _kr.md copy of English MD files."""
import sys
import io
import json
from pathlib import Path

sys.stdin = io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8")
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

sys.path.insert(0, str(Path(__file__).parent))
from translate_utils import is_english, translate

_MD_SUFFIX = ".md"


def get_content_after_edit(tool_name: str, tool_input: dict) -> tuple[str, str]:
    """Return (file_path, content) after a Write or Edit operation."""
    file_path = tool_input.get("file_path", "")

    if tool_name == "Write":
        return file_path, tool_input.get("content", "")

    if tool_name == "Edit":
        try:
            return file_path, Path(file_path).read_text(encoding="utf-8")
        except Exception:
            return file_path, ""

    return file_path, ""


_DISABLE_FILE = Path(__file__).parent.parent / ".translate_write_disabled"


def main():
    # Kill switch: if the sentinel file exists, do nothing (no _kr.md files written).
    if _DISABLE_FILE.exists():
        sys.exit(0)

    try:
        data = json.loads(sys.stdin.read())
    except Exception:
        sys.exit(0)

    tool_name = data.get("tool_name", "")
    if tool_name not in ("Write", "Edit"):
        sys.exit(0)

    tool_input = data.get("tool_input", {})
    file_path, content = get_content_after_edit(tool_name, tool_input)

    if not file_path or not file_path.endswith(_MD_SUFFIX):
        sys.exit(0)

    # Skip files that are already Korean translations
    stem = Path(file_path).stem
    if stem.endswith("_kr"):
        sys.exit(0)

    if not content or not is_english(content):
        sys.exit(0)

    translated = translate(content, to_english=False)
    if not translated:
        sys.exit(0)

    kr_path = Path(file_path).with_stem(stem + "_kr")
    try:
        kr_path.write_text(translated, encoding="utf-8")
        print(f"[translate_write] created: {kr_path}", file=sys.stderr)
    except Exception as e:
        print(f"[translate_write] write error: {e}", file=sys.stderr)


if __name__ == "__main__":
    main()
