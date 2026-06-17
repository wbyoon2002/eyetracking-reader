#!/usr/bin/env bash
# AI 스마트 독서 도우미 실행 스크립트 (macOS / Linux)
# 실행 권한 부여(최초 1회):  chmod +x run.sh
# 실행:  ./run.sh
cd "$(dirname "$0")" || exit 1
echo "Streamlit 서버를 시작합니다... 브라우저에서 http://localhost:8501 로 접속하세요."
streamlit run app.py
