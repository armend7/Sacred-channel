# Upload queue (queue.json)

Sacred Channel uploads go ONLY through Zapier (YouTube upload_video, default connection,
which is the Sacred Channel channel UCvW9FTOcGoHxjoS8IE5RIVA). Before uploading, confirm with
GET https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true that the connection is Sacred Channel.

NEVER use Metricool brand 8372071 for Sacred Channel: since 2026-12-11 its YouTube is the Ekschange channel.

Spacing rule (owner): at most one upload per slot, slots ~6 hours apart (about 4 a day),
so the channel's daily upload limit is never hit.

Each run: take the first item with posted=false whose not_before (Europe/Belgrade) has passed,
check the title is not already on the channel, upload it with its params, set
containsSyntheticMedia=true when synthetic is true, then set posted=true and youtube_id, commit and push.
