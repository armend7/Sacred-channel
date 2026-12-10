# Sacred Channel — daily run (morning 07:00 / night 21:00, Europe/Belgrade)

Each run makes **one ~10-minute Quran recitation video + one Short** and publishes both on YouTube
(@sacredchannell) right away through Windsor.ai, with Metricool (blogId **8372071**, Europe/Belgrade) as the backup.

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
5. Publish now through **Windsor.ai** (primary). Windsor's free plan allows **1 YouTube upload a day** (resets at midnight Pacific):
   the morning run uploads its long video through Windsor; everything else (both Shorts and the night long video), and any
   Windsor refusal, goes through the Metricool backup below. Use `execute_action` with connector `youtube`, account **179241**
   (this is Sacred Channel, channel UCvW9FTOcGoHxjoS8IE5RIVA; account 172347 is Ekschange: never use it here).
   - Long video: action `upload_video`, params `{"video_url": <long.mp4 URL>, "title": <title>, "description": <description>,
     "tags": <tags>, "category_id": "27", "made_for_kids": false, "privacy_status": "public"}`.
     Then action `update_video_thumbnail` with `{"video_id": <returned id>, "image_url": <thumb_long.jpg URL>}`.
   - Short: the same `upload_video` with the Short's file, title (it already ends with #shorts), description and tags.
     YouTube makes a vertical video under 3 minutes a Short on its own. Then `update_video_thumbnail` with thumb_short.jpg.
   - A failed thumbnail is not a failed post: note it and continue.
   **Metricool (backup / when Windsor's daily upload is used):** publish that video through Metricool (`createScheduledPost`, blogId 8372071,
   date = now + 3 min): providers `[{"network":"youtube"}]`, `text` = description, `media` = [video URL],
   `videoThumbnailUrl` = thumb URL, `youtubeData` = `{"title": <title>, "type": "video"|"short", "privacy": "public",
   "tags": <tags>, "category": "EDUCATION", "madeForKids": false, "isAiGeneratedContent": false}`, `autoPublish` true,
   `draft` false, `publicationDate` = `{"dateTime": ..., "timezone": "Europe/Belgrade"}`.
   Never upload the same video through both.
6. Windsor returns the video id and link right away. If Metricool was used, check `getScheduledPosts` about 8 minutes later.
7. `python3 run.py --record out/<date>-<slot>`, then commit `history.json` and push to `claude/pipeline`.
8. Send the user one short message: what was posted (titles), and any problem (for example Metricool's monthly post limit).
