---
name: figurelabs-video
description: Create, edit, extend or view scientific videos in FigureLabs using figurelabs_video. Use when the user asks to turn a description, figure, image(s) or existing video into a scientific video animation, modify or extend a FigureLabs video, or inspect an earlier video version.
---

# Create, edit or extend a scientific video

Use only this plugin's `figurelabs` MCP connection and follow `figurelabs_video`'s live schema.

## Quote before submitting

Video jobs always go through two steps: `action: "quote"` first, then `action: "submit"` (or `action: "retry"` for a failed job) **only after explicit user confirmation** of the exact `quote_id`, `revision`, and `confirmed_total`.

- `operation: "generate"`: text-to-video or image-to-video. Omit unspecified settings so FigureLabs fills defaults (4s, 480p).
- `operation: "edit"`: modify an existing FigureLabs video by passing `source: { source_id, version_id }`. Do not pass `duration`.
- `operation: "extend"`: extend an existing FigureLabs video by passing `source: { source_id, version_id }` and positive integer `extend_seconds` (seconds to add).
- `action: "resolve"`: find candidate media from a project (`source: { session_id }` or `source: { project_url }`). Ask the user if multiple candidates match.
- `action: "show"`: replay an exact video version (`source_id` + `version_id`) without submitting a job or spending credits.

## Settings, audio and references

- **Unsupported settings (`kind: "video_options"`):** explain every conflict and present only the returned `available` / `min`–`max` alternatives, even when a card is shown. Ask the user to choose and stop. Never substitute unsupported settings, fabricate a video locally, or promise longer output via extension. After the user chooses, call `quote` again with the original intent and all sources in order, then wait for confirmation of the new quote.
- **Audio:** omit `audio` unless the user explicitly asks for full mute (`false`) or sound (`true`). Scene phrases like "quiet lab" do not mean mute. For `edit` and `extend`, FigureLabs inherits the source video's audio track when `audio` is omitted.
- **Reference images (generate):** pass every requested image in order (up to 10) via `attachments` or `source.file_ids`, and set `reference_image_count` to the requested count. Do not drop images or silently fall back to single-image or text-to-video if a file is inaccessible.
- **Local files / large media:** use `figurelabs_create_upload_session` with `purpose: "video"` (single POST under 35 MiB, multipart up to 200 MiB) and pass the returned `vu_` ID as `source.file_id`.

## Presenting quotes and handling clarification

- **Hosts with a video widget/card:** the widget handles pricing, confirmation, progress, playback and retries. For normal quotes and running jobs, reply only with the video theme and creative description in the user's language—never repeat settings, prices, confirmation instructions or status, and never submit on the user's behalf.
- **Hosts without a widget:** display the project target (`new_project`), model, duration, ratio, resolution, audio setting, and credits breakdown, then wait for explicit confirmation before calling `submit` with `confirmed: true`, `quote_id`, `revision`, and `confirmed_total`.
- **Clarification:** if a running job returns `clarification`, stop polling immediately, ask only the clarification question, and send the user's answer via `action: "clarify"` with `job_id` and `dispatch_no`.
- **Delivery:** once a video job is running or succeeded, follow [figurelabs-delivery](../figurelabs-delivery/SKILL.md) to track progress via `figurelabs_get_job` (`vjob_*`) and open the project in the host's built-in browser when finished.
