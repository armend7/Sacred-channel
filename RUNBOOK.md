# Sacred Channel — daily run (morning 07:00 / night 21:00, Europe/Belgrade)

Each run makes **one ~10-minute Quran recitation video + one Short** and publishes both on YouTube
(@sacredchannell) right away through Metricool (brand/blogId **8372071**, timezone Europe/Belgrade).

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
5. Publish now (Metricool `createScheduledPost`, date = now + 3 min for the long video, now + 5 min for the Short):
   providers `[{"network":"youtube"}]`, `text` = description, `media` = [video URL], `videoThumbnailUrl` = thumb URL,
   `youtubeData` = `{"title": <title>, "type": "video"|"short", "privacy": "public", "tags": <tags>, "category": "EDUCATION",
   "madeForKids": false, "isAiGeneratedContent": false}`, `autoPublish` true, `draft` false,
   `publicationDate` = `{"dateTime": ..., "timezone": "Europe/Belgrade"}`.
   If the thumbnail is refused (VIDEO_THUMBNAIL_NOT_APPLICABLE), post again without `videoThumbnailUrl`.
6. About 8 minutes later, `getScheduledPosts` for today: both posts should no longer be pending. Note any error.
7. `python3 run.py --record out/<date>-<slot>`, then commit `history.json` and push to `claude/pipeline`.
8. Send the user one short message: what was posted (titles), and any problem (for example Metricool's monthly post limit).
