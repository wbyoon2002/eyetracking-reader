# 📚 AI 스마트 독서 도우미 (제스처 & 아이트래킹)

웹캠으로 **손 제스처**와 **시선(아이트래킹)** 을 인식해 책 페이지를 넘기는 Streamlit 앱입니다.
Gemini API로 텍스트를 요약·인물관계도 분석하고, 한/영 번역과 사전 검색을 제공합니다.

원래 Google Colab(`EYEtracking_test.ipynb`) 전용으로 작성됐던 스크립트를,
**로컬 PC(Windows / macOS / Linux)에서 바로 실행**할 수 있도록 재구성했습니다.
아이트래킹·제스처 인식은 브라우저(MediaPipe JS)에서 동작하므로 OS에 의존하지 않습니다.

## Colab 원본과 달라진 점

| 항목 | 원본 (Colab) | 이 버전 (로컬) |
|------|--------------|----------------|
| 외부 접속 | `cloudflared` 터널 + 외부 URL | `localhost:8501` 직접 접속 |
| 설치 방식 | `wget` + `dpkg` (리눅스 전용) | `pip install -r requirements.txt` |
| API 키 | 코드에 하드코딩 | `.streamlit/secrets.toml` 로 분리 (git 제외) |
| 코드 형태 | 문자열로 `app.py` 생성 후 실행 | `app.py` 직접 실행 |
| 버전 | 16.0 / 16.1 중복 실행 | 최신 개선판 16.1 기준 단일화 |

## 실행 방법

### 1. 패키지 설치 (최초 1회)
```powershell
pip install -r requirements.txt
```
> 이 PC에는 streamlit 등이 이미 설치되어 있을 수 있습니다.

### 2. API 키 설정
`.streamlit/secrets.toml` 에 Gemini API 키가 들어 있습니다.
본인 키로 바꾸려면 해당 파일을 열어 수정하세요. (키 발급: https://aistudio.google.com/app/apikey)

### 3. 실행
공통:
```bash
streamlit run app.py
```
- **Windows**: `run.bat` 더블클릭
- **macOS / Linux**: `chmod +x run.sh` (최초 1회) 후 `./run.sh`

브라우저가 자동으로 `http://localhost:8501` 을 엽니다.

## 사용법

1. **🛠️ 시스템 설정** 에서 모델/글자크기/언어 선택 후 텍스트 입력
2. **🚀 AI 분석 및 페이지 나누기** 클릭 → 요약·인물관계도 생성
3. **📷 스마트 모션 & 시선 컨트롤** 의 웹캠 사용 (브라우저 카메라 권한 허용 필요)
   - ✋ **손 제스처**: 손을 좌→우로 흔들면 `다음`, 우→좌면 `이전`
   - 👀 **시선**: 화면 왼쪽을 0.3초 응시 → `이전`, 오른쪽 응시 → `다음`
   - 빨간 점이 현재 시선 위치를 나타냅니다.

> ⚠️ 웹캠 인식(MediaPipe)은 브라우저에서 동작하므로 **인터넷 연결이 필요**합니다 (CDN 로드).
> 카메라 접근은 `localhost` 또는 HTTPS 에서만 허용됩니다 — `localhost` 접속이면 문제없습니다.

## 파일 구성

```
eyetracking-reader/
├─ app.py                       # 메인 Streamlit 앱
├─ requirements.txt             # 의존성
├─ run.bat                      # Windows 실행 스크립트
├─ run.sh                       # macOS / Linux 실행 스크립트
├─ README.md
├─ .gitignore                   # secrets.toml 등 제외
└─ .streamlit/
   ├─ secrets.toml              # API 키 (git 제외)
   └─ secrets.toml.example      # 키 입력 템플릿
```
