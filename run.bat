@echo off
REM AI 스마트 독서 도우미 실행 스크립트 (Windows)
cd /d "%~dp0"
echo Streamlit 서버를 시작합니다... 브라우저에서 http://localhost:8501 로 접속하세요.
streamlit run app.py
pause
