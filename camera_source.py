# -*- coding: utf-8 -*-
"""
camera 서브모듈의 stream/ 인터페이스에서 OCR 텍스트를 읽어오는 헬퍼.

camera(scripts/monitor.py)와 동일한 방식으로 stream/metadata.json 의 latest_page 를 읽고,
page_0000.json ~ page_{latest:04d}.json 의 text 를 순서대로 합쳐서 반환한다.

reading-assistant(super 레포) 레이아웃 기준 기본 경로는 ../camera/stream 이다.
camera 출력이 없거나 standalone 실행(=camera 폴더가 없는 경우)이면 빈 문자열을 반환한다.
"""
import os
import json

# app.py 와 같은 디렉터리에 위치 → ../camera/stream
DEFAULT_STREAM_DIR = os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "camera", "stream")
)


def load_camera_text(stream_dir: str = DEFAULT_STREAM_DIR) -> str:
    """camera stream/ 에서 전체 OCR 텍스트를 합쳐 반환. 없으면 빈 문자열."""
    meta_path = os.path.join(stream_dir, "metadata.json")
    if not os.path.exists(meta_path):
        return ""
    try:
        with open(meta_path, "r", encoding="utf-8") as f:
            latest_page = int(json.load(f).get("latest_page", -1))
    except Exception:
        return ""

    texts = []
    for page in range(latest_page + 1):
        page_file = os.path.join(stream_dir, f"page_{page:04d}.json")
        if not os.path.exists(page_file):
            continue
        try:
            with open(page_file, "r", encoding="utf-8") as f:
                text = json.load(f).get("text", "").strip()
                if text:
                    texts.append(text)
        except Exception:
            pass

    return "\n\n".join(texts)
