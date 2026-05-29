# Claude Code 한↔영 번역 훅 (claude-code-translate-hook)

로컬 LLM을 이용해 Claude Code 세션을 한국어로 쓰면서도 모델에는 영어로 전달하는 훅 모음입니다.
OpenAI 호환 `/v1/chat/completions` 엔드포인트를 제공하는 로컬 LLM(LM Studio, Ollama, llama.cpp 등)이면 무엇이든 동작합니다.

## 무엇을 해주나요

다섯 개의 훅으로 다음 흐름을 자동화합니다.

| 훅 파일 | 연결 이벤트 | 동작 |
| --- | --- | --- |
| `translate_prompt.py` | `UserPromptSubmit` | 입력 프롬프트가 한국어면 영어로 번역해 Claude에 전달 |
| `translate_read.py` | `PostToolUse` (Read) | 읽은 `.md`/`.txt`/`.rst` 파일이 한국어면 영어로 번역해 Claude에 전달 |
| `translate_stop.py` | `Stop` | Claude의 영어 응답을 한국어로 번역해 터미널에 함께 출력 |
| `translate_write.py` | `PostToolUse` (Write/Edit) | 영어로 저장된 `.md` 파일의 한국어 사본 `*_kr.md` 생성 |
| `context_watch.py` | `Stop` | 세션 컨텍스트 토큰 사용량이 임계치를 넘으면 경고 출력 |

> 원본 파일은 영어 그대로 두고, 번역은 **모델에 전달되는 입력**과 **터미널에 보이는 출력**에만 적용됩니다.
> 단, `translate_write.py`만 디스크에 `*_kr.md` 사본을 추가로 만듭니다(아래 끄는 법 참고).

## 사전 요구사항

- **Python 3.10 이상** (`str | None` 타입 힌트 사용). 외부 패키지 의존성 없음 — 표준 라이브러리만 사용합니다.
- **OpenAI 호환 API를 제공하는 로컬 LLM 서버.** 번역 품질을 위해 다국어를 잘 다루는 중간 크기 이상 모델을 권장합니다(예: Gemma, Qwen, Llama 계열).

## 빠른 설치 (권장)

대화형 설치 스크립트가 OS·Python 경로·LLM 서버·모델을 자동 감지/질문하고, `config.json`과 `settings.json`을 자동으로 작성·병합합니다. 추가 의존성은 없습니다(표준 라이브러리만 사용).

먼저 **로컬 LLM 서버를 켠 뒤**(아래 [2. 로컬 LLM 서버 띄우기](#2-로컬-llm-서버-띄우기) 참고) 자기 OS에 맞게 실행하세요.

**Windows 11**
```powershell
git clone <이 저장소 URL> claude-code-translate-hook
cd claude-code-translate-hook
.\install.bat          # 또는 탐색기에서 install.bat 더블클릭
```

**macOS / Rocky Linux / Ubuntu 24**
```bash
git clone <이 저장소 URL> claude-code-translate-hook
cd claude-code-translate-hook
chmod +x install.sh    # 최초 1회
./install.sh           # 또는: python3 install.py
```

스크립트가 묻는 항목:
1. **LLM 서버 URL** — 흔한 포트(LM Studio `1234`, Ollama `11434` 등)를 자동 감지해 기본값으로 제시하며, 연결 테스트로 로드된 모델 목록을 보여줍니다.
2. **모델 ID** — 엔터를 누르면 런타임에 서버의 첫 모델을 자동 사용합니다.
3. **타임아웃(초)**.
4. **적용 범위** — `1) 이 프로젝트`(특정 프로젝트의 `.claude/settings.json`) 또는 `2) 내 계정 전역`(`~/.claude/settings.json`).

> 실행에 사용한 Python 인터프리터(`sys.executable`) 경로가 훅 명령에 그대로 기록되므로, **번역 훅을 실행할 Python으로 설치 스크립트를 실행**하세요(가상환경을 쓴다면 그 환경에서 실행).
> 여러 번 실행해도 안전합니다 — 기존 등록을 정리한 뒤 다시 등록하므로 훅이 중복되지 않습니다. 서버 주소·모델을 바꿀 때 다시 실행하면 됩니다.

설치 후 Claude Code를 재시작하고 `/hooks`로 등록을 확인하세요.

---

## 수동 설치

설치 스크립트를 쓰지 않고 직접 구성하려면 아래 단계를 따르세요.

### 1. 저장소 클론

```powershell
git clone <이 저장소 URL> claude-code-translate-hook
cd claude-code-translate-hook
```

원하는 위치 어디든 두어도 됩니다. 아래 설정에서 절대 경로만 맞춰주면 됩니다.

### 2. 로컬 LLM 서버 띄우기

자신의 환경에 맞는 서버를 실행하고 OpenAI 호환 엔드포인트 주소를 확인하세요.

**LM Studio**
1. 사용할 모델을 다운로드합니다.
2. `Developer` → `Local Server` 탭에서 서버를 시작합니다.
3. 기본 주소는 `http://localhost:1234/v1` 입니다.

**Ollama**
```powershell
ollama serve
ollama pull qwen2.5:7b   # 예시 모델
```
OpenAI 호환 엔드포인트 주소는 `http://localhost:11434/v1` 입니다.

**llama.cpp / 기타**
`./server` 등으로 OpenAI 호환 서버를 띄우고 해당 주소(`http://localhost:8080/v1` 등)를 확인합니다.

### 3. `hooks/config.json` 수정

자신의 서버 주소와 모델에 맞게 값을 바꿉니다.

```json
{
  "lm_studio_url": "http://localhost:1234/v1",
  "timeout": 120,
  "model": "google/gemma-4-e4b",
  "context_max_tokens": 200000,
  "context_warn_threshold_pct": 50
}
```

| 키 | 설명 |
| --- | --- |
| `lm_studio_url` | 로컬 LLM의 OpenAI 호환 base URL (끝에 `/v1` 포함). Ollama면 `http://localhost:11434/v1` |
| `timeout` | 번역 요청 타임아웃(초). 느린 모델이면 늘리세요 |
| `model` | 사용할 모델 ID. **비워 두거나(`null`) 키를 삭제하면** 서버에 로드된 첫 번째 모델을 자동으로 사용합니다 |
| `context_max_tokens` | 컨텍스트 경고 기준이 되는 최대 토큰 수 |
| `context_warn_threshold_pct` | 이 비율(%)을 넘기면 경고 출력 (예: `50`이면 50%) |

> **모델 자동 감지:** `model`을 지정하지 않으면 `GET /v1/models` 응답의 첫 모델을 씁니다.
> 팀원마다 다른 모델을 쓴다면 각자 `model`을 비워 두는 것이 편합니다.
> (`config.json`은 각자 환경에 맞춰 바꾸는 파일이므로, 공유 시 `.gitignore`에 추가하는 것을 고려하세요.)

### 4. Claude Code `settings.json`에 훅 등록

Claude Code의 settings 파일에 훅을 등록합니다. 적용 범위에 따라 위치를 고르세요.

- 프로젝트 전용: 작업 디렉터리의 `.claude/settings.json`
- 내 계정 전역: `~/.claude/settings.json` (Windows에서는 `%USERPROFILE%\.claude\settings.json`)

아래 예시의 **두 경로를 자기 환경에 맞게 바꾸세요.**
- `python.exe` 경로 — `(Get-Command python).Source`로 확인
- 훅 스크립트 절대 경로 — 클론한 위치 기준

```json
{
  "hooks": {
    "UserPromptSubmit": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "python C:\\path\\to\\claude-code-translate-hook\\hooks\\translate_prompt.py"
          }
        ]
      }
    ],
    "PostToolUse": [
      {
        "matcher": "Read",
        "hooks": [
          {
            "type": "command",
            "command": "python C:\\path\\to\\claude-code-translate-hook\\hooks\\translate_read.py"
          }
        ]
      },
      {
        "matcher": "Write|Edit",
        "hooks": [
          {
            "type": "command",
            "command": "python C:\\path\\to\\claude-code-translate-hook\\hooks\\translate_write.py"
          }
        ]
      }
    ],
    "Stop": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "python C:\\path\\to\\claude-code-translate-hook\\hooks\\translate_stop.py"
          },
          {
            "type": "command",
            "command": "python C:\\path\\to\\claude-code-translate-hook\\hooks\\context_watch.py"
          }
        ]
      }
    ]
  }
}
```

**경로 작성 팁**
- Windows JSON에서는 역슬래시를 `\\`로 이스케이프하거나 슬래시 `/`를 쓰세요.
- macOS/Linux에서는 `python` 대신 `python3`를 쓰거나 가상환경 인터프리터 절대 경로를 지정하세요.
- 이미 `settings.json`에 다른 훅이 있다면 위 항목을 기존 배열에 **병합**하세요(통째로 덮어쓰지 말 것).

### 5. 재시작 후 확인

Claude Code를 재시작하면 훅이 로드됩니다. `/hooks` 명령으로 등록 상태를 확인할 수 있습니다.

## 동작 테스트

로컬 LLM 서버를 켠 상태에서 스모크 테스트를 실행합니다.

```powershell
python test_hooks.py
```

다섯 가지 흐름(서버 연결 → 프롬프트 번역 → Read 번역 → Stop 번역 → `_kr.md` 생성)을 차례로 점검합니다.

테스트는 실행에 사용한 Python(`sys.executable`)과 `hooks/config.json`의 `lm_studio_url`을 그대로 사용하므로, 별도 수정 없이 어떤 환경에서나 동작합니다. 번역 훅을 실행할 Python으로 실행하세요.

## 동작 방식 (언어 감지)

번역은 `translate_utils.py`의 휴리스틱으로 **필요할 때만** 수행됩니다.

- `is_korean()` — 공백 제외 글자 중 한글 비율이 10%를 넘고 충분히 길면 한국어로 판단
- `is_english()` — 한글이 거의 없고 영문 비율이 25%를 넘으면 영어로 판단

따라서 영어 프롬프트나 코드 위주 텍스트는 그대로 통과하며 불필요한 번역 호출이 발생하지 않습니다.

## `*_kr.md` 자동 생성 끄기

`translate_write.py`는 저장소 루트에 `.translate_write_disabled` 파일이 있으면 동작하지 않습니다(킬 스위치).

```powershell
# 끄기: 사본 생성 중단
New-Item -ItemType File .translate_write_disabled

# 켜기: 다시 사본 생성
Remove-Item .translate_write_disabled
```

이 저장소에는 기본적으로 해당 파일이 포함되어 있어, 처음에는 `_kr.md` 자동 생성이 **꺼진 상태**입니다.

## 문제 해결

| 증상 | 확인 사항 |
| --- | --- |
| 번역이 전혀 안 됨 | 로컬 LLM 서버가 켜져 있는지, `config.json`의 `lm_studio_url`이 맞는지 확인 |
| `translation failed` (stderr) | 모델 ID가 틀렸거나 서버 응답 지연 — `model`을 비워 자동 감지하거나 `timeout`을 늘리세요 |
| 한글이 깨져 보임 | 터미널 인코딩이 UTF-8인지 확인 (훅은 stdin/stdout을 UTF-8로 강제하지만 터미널 설정도 영향을 줌) |
| 훅이 로드되지 않음 | `settings.json` 경로/JSON 문법 확인, Claude Code 재시작, `/hooks`로 등록 확인 |
| 번역이 느림 | 더 작고 빠른 모델 사용 또는 `timeout` 조정 |

## 디렉터리 구조

```
claude-code-translate-hook/
├── hooks/
│   ├── config.json          # 로컬 LLM 주소·모델·임계치 설정 (각자 환경에 맞게 수정)
│   ├── translate_utils.py   # 공용: 언어 감지 + 번역 호출
│   ├── translate_prompt.py  # UserPromptSubmit: 한국어 프롬프트 → 영어
│   ├── translate_read.py    # PostToolUse(Read): 한국어 문서 → 영어
│   ├── translate_stop.py    # Stop: 영어 응답 → 한국어 출력
│   ├── translate_write.py   # PostToolUse(Write/Edit): 영문 .md → *_kr.md 사본
│   └── context_watch.py     # Stop: 컨텍스트 토큰 사용량 경고
├── install.py               # 대화형 설치 스크립트 (크로스플랫폼)
├── install.bat              # Windows 런처 (install.py 호출)
├── install.sh               # macOS/Linux 런처 (install.py 호출)
├── test_hooks.py            # 전체 흐름 스모크 테스트
├── .translate_write_disabled # 존재하면 _kr.md 자동 생성 끔(킬 스위치)
└── README.md
```
