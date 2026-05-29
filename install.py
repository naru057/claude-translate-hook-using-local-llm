#!/usr/bin/env python3
"""대화형 설치 스크립트 (크로스플랫폼: Windows / macOS / Linux).

이 저장소를 클론한 뒤 한 번 실행하면:
  1) 현재 Python 인터프리터 경로를 감지하고
  2) 로컬 LLM 서버 주소/모델을 묻고(연결 테스트 포함)
  3) hooks/config.json 을 자기 환경에 맞게 작성하며
  4) Claude Code settings.json 에 다섯 개 훅을 등록(병합)합니다.

표준 라이브러리만 사용하며 추가 의존성이 없습니다. 여러 번 실행해도
기존 훅 등록을 중복으로 추가하지 않습니다(자동 정리 후 재등록).
"""
import sys
import os
import io
import json
import platform
import urllib.request
import urllib.error
from pathlib import Path

# Windows 콘솔에서도 한글이 깨지지 않도록 UTF-8 강제
try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stdin.reconfigure(encoding="utf-8")
except Exception:
    pass

REPO_DIR = Path(__file__).resolve().parent
HOOKS_DIR = REPO_DIR / "hooks"
CONFIG_PATH = HOOKS_DIR / "config.json"

# (event, matcher, [스크립트 파일명...]) — settings.json 에 등록할 훅 정의
HOOK_PLAN = [
    ("UserPromptSubmit", None, ["translate_prompt.py"]),
    ("PostToolUse", "Read", ["translate_read.py"]),
    ("PostToolUse", "Write|Edit", ["translate_write.py"]),
    ("Stop", None, ["translate_stop.py", "context_watch.py"]),
]

# 우리 훅 스크립트 파일명(설정 정리 시 식별용)
OUR_SCRIPTS = {
    "translate_prompt.py",
    "translate_read.py",
    "translate_write.py",
    "translate_stop.py",
    "context_watch.py",
}

# 흔히 쓰는 로컬 LLM 서버 후보 (자동 감지용)
COMMON_SERVERS = [
    "http://localhost:1234/v1",   # LM Studio
    "http://localhost:11434/v1",  # Ollama
    "http://localhost:8080/v1",   # llama.cpp 등
]

BAR = "─" * 60


def ask(prompt: str, default: str = "") -> str:
    """기본값을 표시하며 입력받는다. 엔터 시 기본값 반환."""
    suffix = f" [{default}]" if default else ""
    try:
        val = input(f"{prompt}{suffix}: ").strip()
    except (EOFError, KeyboardInterrupt):
        print("\n설치를 취소했습니다.")
        sys.exit(1)
    return val or default


def probe_models(url: str, timeout: int = 3):
    """{url}/models 를 호출해 로드된 모델 ID 목록을 반환. 실패 시 None."""
    try:
        req = urllib.request.Request(f"{url.rstrip('/')}/models")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return [m["id"] for m in data.get("data", [])]
    except Exception:
        return None


def autodetect_server() -> str | None:
    """흔한 포트를 빠르게 훑어 응답하는 첫 서버 주소를 반환."""
    for url in COMMON_SERVERS:
        if probe_models(url, timeout=1) is not None:
            return url
    return None


def make_command(python: str, script: Path) -> str:
    """settings.json 에 들어갈 command 문자열. 경로는 슬래시 + 따옴표로 감싼다."""
    py = python.replace("\\", "/")
    sc = str(script).replace("\\", "/")
    return f'"{py}" "{sc}"'


def references_our_hook(command: str) -> bool:
    cmd = command.replace("\\", "/")
    return any(name in cmd for name in OUR_SCRIPTS)


def cleanup_existing(hooks: dict):
    """기존 settings 에서 우리 훅이 참조된 항목을 모두 제거(재실행 안전)."""
    for event, groups in list(hooks.items()):
        if not isinstance(groups, list):
            continue
        new_groups = []
        for group in groups:
            entries = group.get("hooks", [])
            kept = [h for h in entries if not references_our_hook(h.get("command", ""))]
            if kept:
                group["hooks"] = kept
                new_groups.append(group)
            elif not entries:
                # 원래 비어 있던 그룹은 보존
                new_groups.append(group)
        if new_groups:
            hooks[event] = new_groups
        else:
            del hooks[event]


def add_hooks(hooks: dict, python: str):
    """HOOK_PLAN 에 따라 훅을 등록한다."""
    for event, matcher, scripts in HOOK_PLAN:
        groups = hooks.setdefault(event, [])
        # 같은 matcher 의 그룹을 찾거나 새로 만든다
        target = None
        for group in groups:
            if group.get("matcher") == matcher or (matcher is None and "matcher" not in group):
                target = group
                break
        if target is None:
            target = {"hooks": []}
            if matcher is not None:
                target["matcher"] = matcher
            groups.append(target)
        target.setdefault("hooks", [])
        for script in scripts:
            cmd = make_command(python, HOOKS_DIR / script)
            target["hooks"].append({"type": "command", "command": cmd})


def write_config(url: str, model: str | None, timeout: int):
    """hooks/config.json 을 갱신(기존 context_* 설정은 보존)."""
    cfg = {}
    if CONFIG_PATH.exists():
        try:
            cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except Exception:
            cfg = {}
    cfg["lm_studio_url"] = url
    cfg["timeout"] = timeout
    cfg["model"] = model  # None 이면 런타임에 첫 모델 자동 감지
    cfg.setdefault("context_max_tokens", 200000)
    cfg.setdefault("context_warn_threshold_pct", 50)
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return cfg


def resolve_settings_path() -> Path:
    """적용 범위를 묻고 대상 settings.json 경로를 반환."""
    print()
    print("훅을 등록할 위치를 선택하세요:")
    print("  1) 이 프로젝트  — 특정 프로젝트의 .claude/settings.json")
    print("  2) 내 계정 전역 — ~/.claude/settings.json (모든 프로젝트에 적용)")
    choice = ask("선택", "2")
    if choice == "1":
        proj = ask("프로젝트 경로", str(Path.cwd()))
        return Path(proj).expanduser().resolve() / ".claude" / "settings.json"
    return Path.home() / ".claude" / "settings.json"


def main():
    print(BAR)
    print("Claude Code 한↔영 번역 훅 — 설치")
    print(BAR)

    os_name = platform.system()  # Windows / Darwin / Linux
    python = sys.executable
    print(f"운영체제   : {os_name} ({platform.release()})")
    print(f"Python     : {python}")
    print(f"훅 디렉터리: {HOOKS_DIR}")
    if not HOOKS_DIR.is_dir():
        print(f"\n[오류] hooks 디렉터리를 찾을 수 없습니다: {HOOKS_DIR}")
        sys.exit(1)

    # ── 1. 로컬 LLM 서버 ───────────────────────────────────────
    print(f"\n{BAR}\n1. 로컬 LLM 서버 설정\n{BAR}")
    detected = autodetect_server()
    if detected:
        print(f"감지된 서버: {detected}")
    default_url = detected or COMMON_SERVERS[0]
    url = ask("LLM 서버 URL (OpenAI 호환, 끝에 /v1)", default_url).rstrip("/")

    models = probe_models(url)
    if models is None:
        print(f"  ⚠ {url} 에 연결하지 못했습니다. 서버를 켠 뒤 다시 실행하거나,")
        print("    이대로 설정만 저장하려면 계속 진행하세요.")
    elif models:
        print(f"  ✓ 연결됨. 로드된 모델: {', '.join(models)}")
    else:
        print("  ✓ 연결됨. (로드된 모델 없음 — 서버에서 모델을 먼저 로드하세요)")

    # ── 2. 모델 선택 ───────────────────────────────────────────
    print(f"\n{BAR}\n2. 모델 선택\n{BAR}")
    print("엔터를 누르면 런타임에 서버의 첫 모델을 자동 사용합니다.")
    default_model = models[0] if models else ""
    model_in = ask("모델 ID (엔터=자동 감지)", default_model)
    model = model_in or None

    timeout_in = ask("번역 타임아웃(초)", "120")
    try:
        timeout = int(timeout_in)
    except ValueError:
        timeout = 120

    cfg = write_config(url, model, timeout)
    print(f"\n  ✓ 설정 저장: {CONFIG_PATH}")
    print(f"    URL={cfg['lm_studio_url']}  model={cfg['model'] or '(자동)'}  timeout={cfg['timeout']}")

    # ── 3. settings.json 등록 ──────────────────────────────────
    print(f"\n{BAR}\n3. Claude Code 훅 등록\n{BAR}")
    settings_path = resolve_settings_path()

    settings = {}
    if settings_path.exists():
        try:
            settings = json.loads(settings_path.read_text(encoding="utf-8"))
            print(f"  기존 설정 파일을 병합합니다: {settings_path}")
        except Exception:
            print(f"  ⚠ 기존 {settings_path} 를 읽지 못했습니다. 새로 작성합니다.")
            settings = {}
    else:
        print(f"  새 설정 파일을 만듭니다: {settings_path}")

    hooks = settings.setdefault("hooks", {})
    cleanup_existing(hooks)   # 이전 등록 제거(중복 방지)
    add_hooks(hooks, python)  # 새로 등록

    settings_path.parent.mkdir(parents=True, exist_ok=True)
    settings_path.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"  ✓ 훅 5개 등록 완료")
    print(f"    UserPromptSubmit: translate_prompt")
    print(f"    PostToolUse(Read): translate_read")
    print(f"    PostToolUse(Write|Edit): translate_write")
    print(f"    Stop: translate_stop, context_watch")

    # ── 완료 ───────────────────────────────────────────────────
    print(f"\n{BAR}")
    print("설치 완료! 다음 단계:")
    print("  • Claude Code를 재시작하고 /hooks 로 등록을 확인하세요.")
    print("  • 동작 점검: python test_hooks.py")
    print(BAR)


if __name__ == "__main__":
    main()
