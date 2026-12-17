# Technical architecture

React UI → authenticated FastAPI REST API → PostgreSQL (or SQLite). Upload stores the recording outside public web roots, creates the meeting, returns queued status, and starts an in-process background task. The task runs speech recognition, optionally speaker diarization, and then structured extraction. The transcript, segments, speakers and output are saved together in a database transaction. React polls the meeting details endpoint. PDF reports are generated on demand from the authorized meeting.

## Entity relationships
- Users 1:N Meetings.
- Meetings 1:1 Recordings (audio only), Transcripts, Summaries.
- Meetings 1:N Speakers.
- Transcripts 1:N TranscriptSegments; Speakers 1:N TranscriptSegments.

Keys are UUID strings. Deletion cascades through related rows. Audio files are removed separately. The relational schema is in app/db.py. For production add migrations and a reconciliation job for orphaned recordings.

## AI pipeline
1. Faster-whisper decodes speech and produces segment timestamps, language and duration.
2. Pyannote optionally produces speaker turns. Assign label based on strongest overlap; no biometric identity matching.
3. Local extraction selects explicit phrases and questions. Optional LLM identifies categories with exact transcript quotes and IDs; large transcripts are chunked by text length.
4. Validate each selected quote and owner/deadline against recorded text. Excerpts are not guarantees of interpretation. Empty results remain empty.
5. Save results; reports link evidence to transcript timestamps.

## API
POST /api/auth/register, POST /api/auth/login, GET/PATCH /api/me
GET /api/meetings?q=&date_from=&date_to=
POST /api/meetings/upload (multipart title and file)
POST /api/meetings/demo (illustrative data)
GET/DELETE /api/meetings/{id}
POST /api/meetings/{id}/retry
GET /api/meetings/{id}/audio
GET /api/meetings/{id}/pdf

Auth required for profile and meeting endpoints (Bearer token). Query ownership checks are applied on each meeting access. Session token is stored in sessionStorage for this project; production should consider secure HttpOnly cookies, CSRF strategy, TLS, retention rules, audit logging, throttling, secret rotation, stronger upload scanning, and independent job workers.

## Limitations
- Local rules may miss decisions, capture proposals, and have limited topic extraction; use optional LLM and human review for a quality improvement.
- Speaker labels are approximate; no verified personal identification.
- No live call capture, calendar, or Zoom integrations (stretch scope).
- PDF uses base fonts; complex non-Latin text needs a suitable embedded Unicode font.
- Processing jobs are not durable across process crashes. PostgreSQL support is implemented; local SQLite is used for automated tests.
- Actual model downloads and provider integration must be tested on target machine.
