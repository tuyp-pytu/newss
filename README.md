# tin-tuc-hang-ngay — PWA Podcast Tự động 10h00 sáng hàng ngày

Gói mã nguồn này đã tích hợp sẵn:
- Giao diện Web App PWA (`index.html`, `manifest.json`, `sw.js`, `icon-192.png`, `icon-512.png`) cài được trực tiếp lên iPhone & Android.
- **Tự động tổng hợp tin & tạo giọng đọc MP3 tiếng Việt lúc 10h00 sáng (GMT+7) mỗi ngày** qua **GitHub Actions** (`.github/workflows/daily-podcast.yml` + `scripts/generate_daily.py`).
- Cơ chế tự động tải `./data/episodes.json` mới nhất mỗi khi bạn mở app trên điện thoại.

## Hướng dẫn cài đặt tự động 10h00 sáng (Miễn phí, khoảng 5 phút)

1. **Tạo repo GitHub mới** (ví dụ `tin-tuc-hang-ngay`, để chế độ **Public** để dùng GitHub Pages miễn phí).
2. **Tải toàn bộ thư mục này lên nhánh `main`** (đảm bảo giữ nguyên cả thư mục ẩn `.github/workflows/daily-podcast.yml`).
3. **Thêm API Key Gemini (miễn phí):**
   - Lấy key tại https://aistudio.google.com/apikey
   - Trên GitHub, vào **Settings → Secrets and variables → Actions → New repository secret**
   - Name: `GEMINI_API_KEY` | Secret: *(dán key của bạn)* → **Add secret**.
4. **Bật GitHub Pages:**
   - Vào **Settings → Pages → Build and deployment → Source: Deploy from a branch → Branch: `main` / `(root)` → Save**.
   - Sau 1–2 phút, bạn nhận đường link HTTPS dạng `https://<tai-khoan>.github.io/tin-tuc-hang-ngay/`.
5. **Chạy thử ngay lần đầu:**
   - Vào tab **Actions → Daily Podcast 10h00 VN → Run workflow** để test. Khoảng 1–2 phút sau, file `data/episodes.json` và `audio/ep-YYYY-MM-DD.mp3` sẽ tự động được đẩy vào repo.
6. **Cài app lên điện thoại:**
   - **iPhone (Safari):** Mở link GitHub Pages → **Chia sẻ → Thêm vào MH chính**.
   - **Android (Chrome):** Mở link GitHub Pages → **⋮ Menu → Cài đặt ứng dụng / Thêm vào màn hình chính**.

Từ hôm sau, GitHub Actions tự chạy mỗi ngày lúc **03:00 UTC (10h00 sáng giờ Việt Nam)**. Bạn chỉ cần mở app trên điện thoại là có sẵn tập mới kèm giọng đọc tiếng Việt!

## Tùy chỉnh giọng đọc tiếng Việt
Trong `.github/workflows/daily-podcast.yml`, sửa biến `TTS_VOICE`:
- `vi-VN-NamMinhNeural` (giọng nam phát thanh viên miền Bắc)
- `vi-VN-HoaiMyNeural` (giọng nữ phát thanh viên)
