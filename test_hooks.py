"""Quick smoke test for all four translation hooks.

설치 직후 연결/번역이 실제로 동작하는지 확인하는 스모크 테스트.
어떤 환경에서든 동작하도록 Python 인터프리터는 현재 실행 중인 것을,
LLM 서버 주소는 hooks/config.json 에서 읽는다.
"""
import subprocess
import json
import sys
import tempfile
from pathlib import Path

HOOKS = Path(__file__).parent / "hooks"

# 현재 이 스크립트를 실행 중인 인터프리터를 그대로 사용 (OS/경로 독립적)
PY = sys.executable

# 서버 주소는 config.json 에서 읽는다 (없으면 LM Studio 기본값)
def _load_server_url() -> str:
    cfg_path = HOOKS / "config.json"
    if cfg_path.exists():
        try:
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            return str(cfg.get("lm_studio_url", "http://localhost:1234/v1")).rstrip("/")
        except Exception:
            pass
    return "http://localhost:1234/v1"

SERVER_URL = _load_server_url()

def run_hook(script: str, stdin_data: dict) -> tuple[int, str, str]:
    result = subprocess.run(
        [PY, str(HOOKS / script)],
        input=json.dumps(stdin_data, ensure_ascii=False),
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return result.returncode, result.stdout.strip(), result.stderr.strip()

def section(title):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print('='*60)

def check(label, condition, detail=""):
    status = "PASS" if condition else "FAIL"
    print(f"  [{status}] {label}")
    if detail:
        print(f"         {detail}")

# ── 1. LLM 서버 연결 확인 ────────────────────────────────────
section("1. LLM 서버 연결 확인")
print(f"  서버: {SERVER_URL}")
import urllib.request, urllib.error
try:
    with urllib.request.urlopen(f"{SERVER_URL}/models", timeout=5) as r:
        models = json.loads(r.read())["data"]
    check("서버 응답", True, f"로드된 모델: {[m['id'] for m in models]}")
except Exception as e:
    check("서버 응답", False, str(e))
    print("\n  로컬 LLM 서버가 실행 중인지, config.json 의 lm_studio_url 이 맞는지 확인하세요.")
    sys.exit(1)

# ── 2. 요구사항 1: 한국어 프롬프트 → 영어 ───────────────────
section("2. [요구사항 1] 한국어 프롬프트 → 영어 번역")
ko_prompt = "안녕하세요. 파이썬으로 피보나치 수열을 구현해줘."
code, out, err = run_hook("translate_prompt.py", {"prompt": ko_prompt})
if out:
    translated = json.loads(out).get("prompt", "")
    check("번역 수행됨", bool(translated))
    check("영어로 번역됨", any(c.isascii() and c.isalpha() for c in translated), f"결과: {translated}")
else:
    check("번역 수행됨", False, f"출력 없음 | stderr: {err}")

section("2b. [요구사항 1] 영어 프롬프트는 통과 (번역 안 함)")
code, out, err = run_hook("translate_prompt.py", {"prompt": "Hello, implement fibonacci in Python."})
check("출력 없음 (통과)", out == "", f"출력: '{out}'")

# ── 3. 요구사항 2: 한국어 MD 읽기 → 영어 ────────────────────
section("3. [요구사항 2] 한국어 MD 파일 내용 → 영어 번역")
ko_content = "# 프로젝트 설명\n\n이 프로젝트는 번역 훅을 테스트합니다.\n\n## 기능\n- 자동 번역\n- 언어 감지"
payload = {
    "tool_name": "Read",
    "tool_input": {"file_path": "test.md"},
    "tool_response": ko_content,
}
code, out, err = run_hook("translate_read.py", payload)
if out:
    result = json.loads(out).get("tool_response", "")
    check("번역 수행됨", bool(result))
    check("영어로 번역됨", any(c.isascii() and c.isalpha() for c in result), f"결과: {result[:80]}...")
else:
    check("번역 수행됨", False, f"출력 없음 | stderr: {err}")

# ── 4. 요구사항 3: Stop 훅 (영어 응답 → 한국어) ─────────────
section("4. [요구사항 3] 영어 응답 → 한국어 번역 출력")
with tempfile.NamedTemporaryFile(mode="w", suffix=".jsonl", delete=False, encoding="utf-8") as f:
    f.write(json.dumps({
        "type": "assistant",
        "message": {
            "role": "assistant",
            "content": [{"type": "text", "text": "Here is the Fibonacci implementation in Python. This function recursively calculates the nth Fibonacci number."}]
        }
    }) + "\n")
    tmp_path = f.name

code, out, err = run_hook("translate_stop.py", {"transcript_path": tmp_path, "stop_hook_active": False})
Path(tmp_path).unlink(missing_ok=True)
check("한국어 번역 출력됨", "한국어 번역" in out, f"출력:\n{out[:200]}" if out else f"출력 없음 | stderr: {err}")

# ── 5. 요구사항 4: 영문 MD 저장 → _kr.md 생성 ───────────────
section("5. [요구사항 4] 영문 MD 저장 시 _kr.md 생성")
with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False, encoding="utf-8", dir=Path.cwd()) as f:
    f.write("# Project Setup\n\nThis guide explains how to set up the project.\n\n## Installation\n\nRun the install script to get started.")
    tmp_md = f.name

code, out, err = run_hook("translate_write.py", {
    "tool_name": "Write",
    "tool_input": {"file_path": tmp_md, "content": Path(tmp_md).read_text(encoding="utf-8")},
    "tool_response": "File written successfully",
})
kr_path = Path(tmp_md).with_stem(Path(tmp_md).stem + "_kr")
created = kr_path.exists()
check("_kr.md 파일 생성됨", created, str(kr_path))
if created:
    content = kr_path.read_text(encoding="utf-8")
    check("한국어 내용 포함", any(ord(c) > 0xAC00 for c in content), f"내용: {content[:80]}...")
    kr_path.unlink()
Path(tmp_md).unlink(missing_ok=True)

print(f"\n{'='*60}")
print("  테스트 완료")
print('='*60)
