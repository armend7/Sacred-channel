# Sacred Channel — daily run (morning 07:00 / night 21:00, Europe/Belgrade)

Each run makes **one ~10-minute Quran recitation video + one Short** and publishes both on YouTube
(@sacredchannell) right away through Windsor.ai and Zapier (free plans), with Metricool (blogId **8372071**) as the backup.

Content rules (never break):
- Real recitation only (Sheikh Abdul Basit, archive.org per-verse files). No AI recitation, no music.
- On-screen meaning: Abdullah Yusuf Ali 1934 (public domain), from `data/`.
- Free Unsplash photos only (`images/`). Nothing political. Ekschange is a separate project: never touch it.

## Steps
1. Attach the repo `armend7/sacred-channel` with push access, clone it, `git checkout claude/pipeline`.
2. `pip install --break-system-packages -q hijri-converter numpy opencv-python-headless pillow` (skip what is installed). `ffmpeg` must exist.
3. `python3 run.py --slot <morning|night>` (about 15 minutes). If it prints ALREADY POSTED, stop: that slot is done. Output: `out/<date>-<slot>/` with
   `long.mp4`, `short.mp4`, `thumb_long.jpg`, `thumb_short.jpg`, `post.json` (titles, descriptions, tags).
4. Host the media on the `claude/media` branch, replacing the previous day's files so the repo stays small:
   ```
   M=/tmp/media && rm -rf $M && mkdir -p $M/<date>-<slot> && cd $M && git init -q && git checkout -q -b media
   cp <out>/{long.mp4,thumb_long.jpg,thumb_short.jpg} <date>-<slot>/ && git add -A && git commit -qm "<date> <slot> long"
   git remote add origin <same remote URL as the clone> && git push -f origin media:claude/media
   cp <out>/short.mp4 <date>-<slot>/ && git add -A && git commit -qm "<date> <slot> short" && git push origin media:claude/media
   ```
   URLs: `https://raw.githubusercontent.com/armend7/sacred-channel/claude/media/<date>-<slot>/<file>` — check each returns 200 (`curl -sI`).
5. Publish now. Each video goes through exactly ONE service (never upload the same video twice):
   - **Morning long video → Windsor.ai** (free plan: 1 YouTube upload a day, resets at midnight Pacific).
     `execute_action`, connector `youtube`, account **179241** (= Sacred Channel UCvW9FTOcGoHxjoS8IE5RIVA; account 172347 is
     Ekschange: never use it), action `upload_video`, params `{"video_url": <URL>, "title": ..., "description": ..., "tags": [...],
     "category_id": "27", "made_for_kids": false, "privacy_status": "public"}`; then `update_video_thumbnail`
     `{"video_id": <id>, "image_url": <thumb URL>}`.
   - **Both Shorts and the night long video → Zapier** (free plan: 100 tasks a month; one upload = one task, thumbnail included).
     `execute_zapier_write_action`, selected_api `YouTubeV4CLIAPI`, action `upload_video` (tool_name `youtube_upload_video`),
     params `{"title": ..., "description": ..., "video": <video URL>, "thumbnail": <thumb URL>, "privacy_status": "public",
     "tags": [...], "category_id": "27", "made_for_kids": false, "default_language": "en", "default_audio_language": "ar"}`.
     The default YouTube connection there is Sacred Channel; check with `find_channel` if in doubt.
     If Windsor's daily upload is already used, the morning long video also goes through Zapier.
   - **Backup — Metricool**, only when Zapier or Windsor refuses (limit reached or error twice): `createScheduledPost`, blogId 8372071,
     date = now + 3 min: providers `[{"network":"youtube"}]`, `text` = description, `media` = [video URL], `videoThumbnailUrl` =
     thumb URL, `youtubeData` = `{"title": ..., "type": "video"|"short", "privacy": "public", "tags": [...], "category": "EDUCATION",
     "madeForKids": false, "isAiGeneratedContent": false}`, `autoPublish` true, `draft` false,
     `publicationDate` = `{"dateTime": ..., "timezone": "Europe/Belgrade"}`.
   - When any service hits a plan limit, say so in the summary and name free alternatives the owner could connect.
6. Windsor returns the video id and link right away. If Metricool was used, check `getScheduledPosts` about 8 minutes later.
7. `python3 run.py --record out/<date>-<slot>`, then commit `history.json` and push to `claude/pipeline`.
8. Send the user one short message: what was posted (titles), and any problem (for example Metricool's monthly post limit).
