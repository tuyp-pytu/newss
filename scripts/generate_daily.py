#!/usr/bin/env python3
"""Tự động tổng hợp tin tức chính trị - xã hội VN & thế giới lúc 10h00 sáng (GMT+7),
xuất kịch bản 3 lớp vào data/episodes.json và tạo file audio MP3 tiếng Việt bằng edge-tts.
"""

import asyncio
import datetime
import json
import os
import re
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

import edge_tts
import feedparser
from google import genai
from mutagen.mp3 import MP3

# --- Cấu hình ---
ROOT = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT / "data" / "episodes.json"
AUDIO_DIR = ROOT / "audio"
TZ_VN = ZoneInfo("Asia/Ho_Chi_Minh")
MAX_EPISODES = 30
VOICE_VI = os.environ.get("TTS_VOICE", "vi-VN-NamMinhNeural")  # hoặc vi-VN-HoaiMyNeural
MODEL_NAME = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")

RSS_FEEDS = {
    "VN": [
        ("VnExpress Thời sự", "https://vnexpress.net/rss/thoi-su.rss"),
        ("VietNamNet Chính trị", "https://vietnamnet.vn/rss/chinh-tri.rss"),
        ("Tuổi Trẻ Thời sự", "https://tuoitre.vn/rss/thoi-su.rss"),
    ],
    "TG": [
        ("VnExpress Thế giới", "https://vnexpress.net/rss/the-gioi.rss"),
        ("BBC World", "https://feeds.bbci.co.uk/news/world/rss.xml"),
        ("Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml"),
    ],
}


def strip_html(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"\s+", " ", text).strip()


def fetch_rss_items(limit_per_feed: int = 6) -> dict:
    collected = {"VN": [], "TG": []}
    for group, feeds in RSS_FEEDS.items():
        for source_name, url in feeds:
            try:
                parsed = feedparser.parse(url)
                for entry in parsed.entries[:limit_per_feed]:
                    title = strip_html(entry.get("title", ""))
                    summary = strip_html(entry.get("summary", ""))
                    link = entry.get("link", "")
                    if title:
                        collected[group].append(
                            {
                                "source": source_name,
                                "title": title,
                                "summary": summary[:320],
                                "link": link,
                            }
                        )
            except Exception as exc:
                print(f"[WARN] Không đọc được RSS {source_name}: {exc}", file=sys.stderr)
    return collected


def build_prompt(today_str: str, rss_data: dict) -> str:
    vn_block = "\n".join(
        f"- [{item['source']}] {item['title']}: {item['summary']}"
        for item in rss_data["VN"]
    )
    tg_block = "\n".join(
        f"- [{item['source']}] {item['title']}: {item['summary']}"
        for item in rss_data["TG"]
    )
    return f"""Bạn là biên tập viên podcast thời sự tiếng Việt của kênh "tin-tuc-hang-ngay".
Hôm nay là ngày {today_str} (giờ Việt Nam). Dưới đây là các đầu tin mới nhất thu thập từ RSS trong 24 giờ qua:

=== TIN VIỆT NAM ===
{vn_block}

=== TIN THẾ GIỚI ===
{tg_block}

Hãy biên tập MỘT tập podcast tổng hợp thời lượng khoảng 8–10 phút (tổng khoảng 1.150–1.350 từ).
Yêu cầu nghiêm ngặt:
1. Chỉ dựa vào dữ liệu tin tức đã cung cấp (tuyệt đối không bịa số liệu, tên người, ngày tháng hoặc trích dẫn).
2. Cấu trúc các chương:
   - Chương 0: category = "Mở đầu" (chào mừng, điểm nhanh tiêu đề)
   - 2–3 chương: category = "VN" (Tin nóng Chính trị – Xã hội Việt Nam)
   - 3 chương: category = "TG" (Tin nóng Chính trị Thế giới / Khu vực)
   - Chương cuối: category = "Tổng kết" (tóm lược bức tranh & lời chào kết)
3. Mỗi chương VN/TG phải trình bày rõ 3 lớp:
   - summary: Tóm tắt diễn biến khách quan kèm tên nguồn báo.
   - expert: Phân tích / góc nhìn chuyên gia hoặc phản ứng chính thức các bên có trong tin; nếu bản tin gốc chưa có bình luận chuyên gia độc lập thì ghi rõ "Hiện chưa có phân tích chuyên gia độc lập trong các nguồn sáng nay" và nêu bối cảnh/phản ứng chính thức.
   - assessment: Đánh giá tổng hợp ngắn gọn về tác động thực tiễn và điểm cần theo dõi tiếp theo.
4. Trả về DUY NHẤT một object JSON hợp lệ (không bọc ```json) đúng cấu trúc:
{{
  "title": "Điểm tin Chính trị – Xã hội VN & Thế giới ({today_str})",
  "subtitle": "Mô tả ngắn 1 câu liệt kê các chủ đề chính",
  "chapters": [
    {{
      "id": "ch-0",
      "category": "Mở đầu",
      "title": "...",
      "summary": "...",
      "expert": "...",
      "assessment": "...",
      "sources": ["Tên nguồn 1", "Tên nguồn 2"]
    }}
  ]
}}
"""


def generate_episode_json(today_str: str, rss_data: dict) -> dict:
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("Thiếu biến môi trường GEMINI_API_KEY trong GitHub Secrets.")
    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=build_prompt(today_str, rss_data),
        config={"response_mime_type": "application/json"},
    )
    raw = (response.text or "").strip()
    raw = re.sub(r"^```(?:json)?\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)
    return json.loads(raw)


def chapter_to_narration(ch: dict) -> str:
    parts = [ch.get("title", "").strip()]
    if ch.get("summary"):
        parts.append(ch["summary"].strip())
    if ch.get("expert"):
        parts.append(ch["expert"].strip())
    if ch.get("assessment"):
        parts.append("Đánh giá tổng hợp: " + ch["assessment"].strip())
    return ". ".join(p.rstrip(".") for p in parts if p) + "."


async def synthesize_mp3(text: str, out_path: Path) -> None:
    communicate = edge_tts.Communicate(text=text, voice=VOICE_VI, rate="+0%")
    await communicate.save(str(out_path))


def format_mmss(sec: int) -> str:
    sec = max(0, int(sec))
    return f"{sec // 60:02d}:{sec % 60:02d}"


def assign_chapter_timestamps(chapters: list, total_audio_sec: int) -> None:
    weights = []
    for ch in chapters:
        txt = chapter_to_narration(ch)
        weights.append(max(10, len(txt.split())))
    total_w = sum(weights) or 1
    cursor = 0
    for idx, ch in enumerate(chapters):
        ch["id"] = f"ch-{idx}"
        if idx == len(chapters) - 1:
            dur = max(1, total_audio_sec - cursor)
        else:
            dur = max(10, round((weights[idx] / total_w) * total_audio_sec))
        ch["startSec"] = cursor
        ch["durationSec"] = dur
        ch["timecode"] = f"{format_mmss(cursor)} – {format_mmss(cursor + dur)}"
        cursor += dur


def load_existing_episodes() -> list:
    if DATA_FILE.exists():
        try:
            data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return data
        except Exception:
            pass
    return []


def main() -> None:
    now_vn = datetime.datetime.now(TZ_VN)
    date_iso = now_vn.strftime("%Y-%m-%d")
    date_vn = now_vn.strftime("%d/%m/%Y")
    ep_id = f"ep-{date_iso}"

    print(f"[INFO] Bắt đầu tổng hợp tập {ep_id} ({date_vn})...")
    episodes = load_existing_episodes()
    if any(ep.get("id") == ep_id for ep in episodes) and os.environ.get("FORCE_REGEN") != "1":
        print(f"[INFO] Tập {ep_id} đã tồn tại. Bỏ qua (đặt FORCE_REGEN=1 để tạo lại).")
        return

    rss_data = fetch_rss_items()
    if not rss_data["VN"] and not rss_data["TG"]:
        raise RuntimeError("Không lấy được tin RSS nào.")

    draft = generate_episode_json(date_vn, rss_data)
    chapters = draft.get("chapters") or []
    if not chapters:
        raise RuntimeError("JSON từ Gemini không có danh sách chapters.")

    full_script = "\n\n".join(chapter_to_narration(ch) for ch in chapters)
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    mp3_path = AUDIO_DIR / f"{ep_id}.mp3"

    print(f"[INFO] Đang tạo giọng đọc tiếng Việt ({VOICE_VI})...")
    asyncio.run(synthesize_mp3(full_script, mp3_path))

    audio_info = MP3(str(mp3_path))
    total_sec = max(60, int(round(audio_info.info.length)))
    assign_chapter_timestamps(chapters, total_sec)

    new_ep = {
        "id": ep_id,
        "title": draft.get("title") or f"Điểm tin Chính trị – Xã hội VN & Thế giới ({date_vn})",
        "date": date_iso,
        "subtitle": draft.get("subtitle") or "Tổng hợp tự động mỗi sáng lúc 10h00 (GMT+7).",
        "isBuiltIn": True,
        "audioSrc": f"./audio/{ep_id}.mp3",
        "audioDurationSec": total_sec,
        "chapters": chapters,
    }

    episodes = [ep for ep in episodes if ep.get("id") != ep_id]
    episodes.insert(0, new_ep)
    episodes = episodes[:MAX_EPISODES]

    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    DATA_FILE.write_text(json.dumps(episodes, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[DONE] Đã lưu {DATA_FILE} và {mp3_path} ({format_mmss(total_sec)}).")


if __name__ == "__main__":
    main()
