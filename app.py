# -*- coding: utf-8 -*-
"""
📚 AI 스마트 독서 도우미 (Ver 16.1) - 제스처 & 아이트래킹 통합본

Google Colab 전용으로 작성됐던 EYEtracking_test.ipynb를 로컬 Windows PC에서
바로 실행할 수 있도록 재구성한 버전입니다.

- cloudflared 터널 / wget / dpkg (리눅스 전용) 제거 → localhost 로 직접 접속
- 하드코딩돼 있던 Gemini API 키를 .streamlit/secrets.toml 또는 환경변수로 분리

실행:  streamlit run app.py   (또는 run.bat 더블클릭)
"""

import os
import xml.etree.ElementTree as ET

import requests
import streamlit as st
import streamlit.components.v1 as components
import google.generativeai as genai
from deep_translator import GoogleTranslator

from camera_source import load_camera_text, DEFAULT_STREAM_DIR

# ============================================================
# API 키 설정 (코드에 하드코딩하지 않음)
#   1순위: .streamlit/secrets.toml 의 GEMINI_API_KEY
#   2순위: 환경변수 GEMINI_API_KEY
# ============================================================
def _load_api_key() -> str:
    try:
        if "GEMINI_API_KEY" in st.secrets:
            return st.secrets["GEMINI_API_KEY"]
    except Exception:
        pass
    return os.environ.get("GEMINI_API_KEY", "")


MY_API_KEY = _load_api_key()

st.set_page_config(page_title="AI 독서 도우미 Pro Ver 16.1", layout="wide")

if not MY_API_KEY:
    st.error(
        "Gemini API 키가 설정되지 않았습니다.\n\n"
        "`.streamlit/secrets.toml` 파일에 다음과 같이 입력하거나,\n"
        "환경변수 `GEMINI_API_KEY` 를 설정하세요.\n\n"
        '```toml\nGEMINI_API_KEY = "여기에_본인_키_입력"\n```'
    )
    st.stop()

genai.configure(api_key=MY_API_KEY)


@st.cache_resource
def get_all_available_models():
    try:
        return [
            m.name
            for m in genai.list_models()
            if "generateContent" in m.supported_generation_methods
        ]
    except Exception:
        return ["models/gemini-1.5-flash", "models/gemini-pro"]


available_models = get_all_available_models()


# 페이지 당 글자 수를 500자 내외로 조절하는 로직
def chunk_text(text, max_chars=500):
    paragraphs = text.split("\n")
    pages, current_page = [], ""
    for p in paragraphs:
        if len(p) > max_chars:
            sentences = p.replace(". ", ".\n").split("\n")
            for s in sentences:
                if len(current_page) + len(s) > max_chars:
                    pages.append(current_page.strip())
                    current_page = s + " "
                else:
                    current_page += s + " "
        else:
            if len(current_page) + len(p) > max_chars:
                pages.append(current_page.strip())
                current_page = p + "\n"
            else:
                current_page += p + "\n"

    if current_page.strip():
        pages.append(current_page.strip())
    return pages if pages else ["내용이 없습니다."]


def lookup_multilingual_dictionary(word, mode, model):
    word = word.strip()
    if not word:
        return None
    if "한국어" in mode:
        api_key = "63499AD060FC528FA6CD5B129BC9CA8E"
        url = f"https://stdict.korean.go.kr/api/search.do?key={api_key}&type_search=search&q={word}"
        try:
            res = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=3)
            if res.status_code == 200 and "<item>" in res.text:
                root = ET.fromstring(res.content)
                meanings = []
                for item in root.findall(".//item")[:3]:
                    w, p, d = item.find("word"), item.find("pos"), item.find("definition")
                    meanings.append(f"**{w.text}** ({p.text}): {d.text}")
                return meanings
        except Exception:
            pass
        return [model.generate_content(f"'{word}' 뜻풀이 한줄 요약.").text]
    else:
        url = f"https://api.dictionaryapi.dev/api/v2/entries/en/{word}"
        try:
            res = requests.get(url, timeout=3)
            if res.status_code == 200:
                meanings = [
                    f"**{word}** ({m['partOfSpeech']}): {m['definitions'][0]['definition']}"
                    for m in res.json()[0]["meanings"][:2]
                ]
                return meanings
        except Exception:
            pass
        return [model.generate_content(f"English definition of '{word}' in one line.").text]


# --- 세션 상태 ---
for key in [
    "current_page_idx",
    "summary_text",
    "character_map",
    "pages",
    "processed_text_hash",
    "processed_model",
]:
    if key not in st.session_state:
        st.session_state[key] = (
            0
            if key == "current_page_idx"
            else ("" if key in ["summary_text", "character_map"] else (None if key != "pages" else []))
        )

# 카메라/업로드/직접입력이 공유하는 본문 텍스트 (text_area 위젯 키)
st.session_state.setdefault("reader_input", "")

st.title("📖 AI 맞춤형 독서 도우미 Pro")

# 1. 설정 영역
with st.expander("🛠️ 시스템 설정 및 텍스트 입력", expanded=True):
    col_cfg1, col_cfg2 = st.columns(2)
    with col_cfg1:
        selected_model_name = st.selectbox("🤖 AI 모델 선택", available_models, index=0)
        model = genai.GenerativeModel(selected_model_name)
        font_size = st.slider("🔤 글자 크기 조절 (pt)", min_value=6, max_value=42, value=22, step=2)
    with col_cfg2:
        lang_mode = st.radio("🌐 언어 모드", ["한국어 🇰🇷", "English 🇺🇸"], index=0, horizontal=True)

    # 📷 카메라(OCR) 연동: camera 서브모듈의 stream/ 에서 최신 OCR 텍스트를 불러온다.
    cam_dir = st.text_input("📷 카메라 stream 경로", value=DEFAULT_STREAM_DIR)
    if st.button("📷 카메라 최신 스캔 불러오기"):
        camera_text = load_camera_text(cam_dir)
        if camera_text:
            st.session_state["reader_input"] = camera_text
            st.success(f"카메라에서 {camera_text.count(chr(10) * 2) + 1}개 페이지를 불러왔습니다.")
        else:
            st.warning("카메라 출력이 없습니다. 먼저 camera로 책을 촬영하세요.")

    uploaded_file = st.file_uploader("텍스트 파일(.txt)", type=["txt"])
    if uploaded_file:
        st.session_state["reader_input"] = uploaded_file.getvalue().decode("utf-8")

    text_area_input = st.text_area("텍스트 직접 입력:", key="reader_input", height=100)

if st.button("🚀 AI 분석 및 페이지 나누기", use_container_width=True):
    if text_area_input.strip():
        current_hash = hash(text_area_input)
        if (
            st.session_state.processed_text_hash != current_hash
            or st.session_state.processed_model != selected_model_name
        ):
            with st.spinner("AI 분석 중..."):
                st.session_state.summary_text = model.generate_content(
                    f"3줄 요약:\n{text_area_input}"
                ).text
                st.session_state.character_map = model.generate_content(
                    f"인물관계 10줄 이내:\n{text_area_input}"
                ).text
            st.session_state.pages = chunk_text(text_area_input, max_chars=500)
            st.session_state.current_page_idx = 0
            st.session_state.processed_text_hash = current_hash
            st.session_state.processed_model = selected_model_name
    else:
        st.warning("내용을 입력하세요.")

# 3. 메인 리더 영역
if st.session_state.pages:
    idx = st.session_state.current_page_idx
    raw_page = st.session_state.pages[idx]

    if "English" in lang_mode:
        with st.spinner("Translating..."):
            display_page = GoogleTranslator(source="auto", target="en").translate(raw_page)
            display_summary = GoogleTranslator(source="auto", target="en").translate(
                st.session_state.summary_text
            )
            display_char = GoogleTranslator(source="auto", target="en").translate(
                st.session_state.character_map
            )
        labels = {"book": "Reader", "sum": "Summary", "char": "Characters", "dict": "Dictionary"}
    else:
        display_page, display_summary, display_char = (
            raw_page,
            st.session_state.summary_text,
            st.session_state.character_map,
        )
        labels = {"book": "📖 책 리더", "sum": "✨ AI 요약", "char": "👥 인물관계도", "dict": "🔍 사전"}

    col_left, col_right = st.columns([4, 3], gap="large")

    with col_left:
        st.subheader(labels["book"])
        st.markdown(
            f"""
        <div style="font-size: {font_size}pt; line-height: 1.6; padding: 25px; border-radius: 10px; border: 2px solid #e0e0e0; min-height: 400px; white-space: pre-wrap; background: white; color: black;">
            {display_page}
        </div><br>
        """,
            unsafe_allow_html=True,
        )

        n1, n2, n3 = st.columns([1, 1, 1])
        with n1:
            if st.button(
                "이전" if "한국어" in lang_mode else "Prev",
                disabled=(idx == 0),
                use_container_width=True,
            ):
                st.session_state.current_page_idx -= 1
                st.rerun()
        with n2:
            st.markdown(
                f"<h5 style='text-align:center;'>{idx+1} / {len(st.session_state.pages)}</h5>",
                unsafe_allow_html=True,
            )
        with n3:
            if st.button(
                "다음" if "한국어" in lang_mode else "Next",
                disabled=(idx == len(st.session_state.pages) - 1),
                use_container_width=True,
            ):
                st.session_state.current_page_idx += 1
                st.rerun()

        # 카메라 뷰어 (제스처 + 아이트래킹 탑재)
        st.markdown("### 📷 스마트 모션 & 시선 컨트롤")
        WEBCAM_HTML = """
        <div style="display: flex; flex-direction: column; align-items: center; background: #f9f9f9; padding: 10px; border-radius: 10px; border: 1px dashed #ccc; position: relative;">
            <video id="local_webcam" autoplay playsinline style="width: 100%; max-width: 400px; border-radius: 8px; transform: scaleX(-1); border: 2px solid #333;"></video>
            <canvas id="output_canvas" style="position: absolute; top: 10px; width: 100%; max-width: 400px; border-radius: 8px; transform: scaleX(-1); pointer-events: none;"></canvas>
            <p id="status_text" style="margin-top: 10px; font-size: 14px; font-weight: bold; color: #333;">빨간 점을 이용해 시선을 확인하세요. 좌/우 응시 시 페이지가 넘어갑니다.</p>
        </div>
        <script src="https://cdn.jsdelivr.net/npm/@mediapipe/camera_utils/camera_utils.js"></script>
        <script src="https://cdn.jsdelivr.net/npm/@mediapipe/drawing_utils/drawing_utils.js"></script>
        <script src="https://cdn.jsdelivr.net/npm/@mediapipe/hands/hands.js"></script>
        <script src="https://cdn.jsdelivr.net/npm/@mediapipe/face_mesh/face_mesh.js"></script>
        <script>
            const video = document.getElementById('local_webcam');
            const canvas = document.getElementById('output_canvas');
            const ctx = canvas.getContext('2d');
            const status = document.getElementById('status_text');

            function clickBtn(txt1, txt2) {
                const btns = window.parent.document.querySelectorAll('button');
                for (let b of btns) {
                    if ((b.innerText.includes(txt1) || b.innerText.includes(txt2)) && !b.disabled) { b.click(); return; }
                }
            }

            let hX = [];
            let cd = 0;
            let eyeLookCounter = 0;
            let lastGaze = 'center';

            function onHandResults(res) {
                if (cd > 0) { hX = []; return; }
                if (res.multiHandLandmarks && res.multiHandLandmarks.length > 0) {
                    const lm = res.multiHandLandmarks[0];
                    window.drawConnectors(ctx, lm, window.HAND_CONNECTIONS, {color: '#00FF00', lineWidth: 2});
                    hX.push(lm[0].x); if (hX.length > 10) hX.shift();
                    if (hX.length === 10) {
                        const d = hX[9] - hX[0];
                        if (d < -0.15) { clickBtn('다음', 'Next'); cd = 40; }
                        else if (d > 0.15) { clickBtn('이전', 'Prev'); cd = 40; }
                    }
                } else hX = [];
            }

            function onFaceResults(res) {
                // 매 프레임 캔버스 초기화 (손과 얼굴 모두 지워지게 통합 처리)
                canvas.width = video.videoWidth; canvas.height = video.videoHeight;
                ctx.clearRect(0, 0, canvas.width, canvas.height);

                if (cd > 0) {
                    cd--; eyeLookCounter = 0;
                    // 쿨다운 중일 때는 화면 중앙에 파란점 표시
                    ctx.beginPath(); ctx.arc(canvas.width/2, canvas.height/2, 10, 0, 2*Math.PI);
                    ctx.fillStyle = 'blue'; ctx.fill();
                    return;
                }

                if (res.multiFaceLandmarks && res.multiFaceLandmarks.length > 0) {
                    const lm = res.multiFaceLandmarks[0];

                    const rOuter = lm[33]; const rInner = lm[133]; const rIris = lm[468];
                    const lInner = lm[362]; const lOuter = lm[263]; const lIris = lm[473];

                    if (rOuter && rInner && rIris && lInner && lOuter && lIris) {
                        const rRatio = (rIris.x - rOuter.x) / (rInner.x - rOuter.x);
                        const lRatio = (lIris.x - lInner.x) / (lOuter.x - lInner.x);
                        const avgRatio = (rRatio + lRatio) / 2;

                        // 1. 빨간점 위치 계산 (비율을 캔버스 너비로 증폭하여 매핑)
                        let gazeX = (avgRatio - 0.42) * (canvas.width / 0.16);
                        gazeX = canvas.width - gazeX; // 거울 모드 화면에 맞게 반전
                        gazeX = Math.max(20, Math.min(canvas.width - 20, gazeX)); // 화면 밖 이탈 방지

                        // 빨간 점 렌더링
                        ctx.beginPath();
                        ctx.arc(gazeX, canvas.height / 2, 10, 0, 2 * Math.PI);
                        ctx.fillStyle = 'red';
                        ctx.fill();
                        ctx.lineWidth = 2;
                        ctx.strokeStyle = 'white';
                        ctx.stroke();

                        // 2. 민감도 최적화 (0.44 및 0.56)
                        if (avgRatio < 0.44) {
                            if (lastGaze === 'left') eyeLookCounter++;
                            else { lastGaze = 'left'; eyeLookCounter = 1; }
                        } else if (avgRatio > 0.56) {
                            if (lastGaze === 'right') eyeLookCounter++;
                            else { lastGaze = 'right'; eyeLookCounter = 1; }
                        } else {
                            lastGaze = 'center'; eyeLookCounter = 0;
                        }

                        // 응시 중일 때 애니메이션 링 렌더링
                        if (eyeLookCounter > 0) {
                            ctx.beginPath();
                            ctx.arc(gazeX, canvas.height / 2, 10 + (eyeLookCounter * 3), 0, 2 * Math.PI);
                            ctx.strokeStyle = 'rgba(255, 0, 0, 0.5)';
                            ctx.lineWidth = 4;
                            ctx.stroke();
                        }

                        // 3. 트리거 속도 단축: 10프레임 (약 0.3초) 고정 시 클릭 발동
                        if (eyeLookCounter > 10) {
                            if (lastGaze === 'left') {
                                status.innerText = "👀 이전 페이지 클릭됨!";
                                clickBtn('이전', 'Prev'); cd = 40;
                            }
                            else if (lastGaze === 'right') {
                                status.innerText = "👀 다음 페이지 클릭됨!";
                                clickBtn('다음', 'Next'); cd = 40;
                            }
                            eyeLookCounter = 0;
                        }
                    }
                }
            }

            const hands = new window.Hands({locateFile: (f) => `https://cdn.jsdelivr.net/npm/@mediapipe/hands/${f}`});
            hands.setOptions({maxNumHands: 1, modelComplexity: 0, minDetectionConfidence: 0.7});
            hands.onResults(onHandResults);

            const faceMesh = new window.FaceMesh({locateFile: (f) => `https://cdn.jsdelivr.net/npm/@mediapipe/face_mesh/${f}`});
            faceMesh.setOptions({maxNumFaces: 1, refineLandmarks: true, minDetectionConfidence: 0.6, minTrackingConfidence: 0.6});
            faceMesh.onResults(onFaceResults);

            new window.Camera(video, {
                onFrame: async () => {
                    await hands.send({image: video});
                    await faceMesh.send({image: video});
                },
                width: 400, height: 300
            }).start();
        </script>
        """
        components.html(WEBCAM_HTML, height=450)

    with col_right:
        st.subheader(labels["sum"])
        st.info(display_summary)
        st.subheader(labels["char"])
        st.success(display_char)
        st.divider()
        st.subheader(labels["dict"])
        word = st.text_input("검색어 입력 (Enter)")
        if word:
            res = lookup_multilingual_dictionary(word, lang_mode, model)
            for r in res:
                st.write(f"• {r}")
