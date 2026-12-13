# canvas-mcp

A read-only cache of your [Canvas LMS](https://www.instructure.com/canvas)
courses, served to AI assistants over the
[Model Context Protocol](https://modelcontextprotocol.io). Point Claude,
ChatGPT or any MCP client at it and ask "what's due this week?", "what do I
need on the final for a B?" or "find the lecture on molecular orbitals".

It is plain Python (standard library plus two hash-pinned wheels),
built to run as a small Kubernetes pod but usable anywhere. Try it without a
Canvas account:

```sh
pip install git+https://github.com/JEFF7712/canvas-mcp
canvas-mcp --demo            # stdio MCP server on a synthetic snapshot
```

See the [release notes](CHANGELOG.md), [query guide](#composable-queries)
and [roadmap](ROADMAP.md).

## What it does

- **Syncs on a schedule** (default 30 minutes) with your personal Canvas API
  token: courses, grades, assignment groups and rubrics, submission comments,
  modules, pages, front pages, announcements, discussions, classic quizzes,
  course staff, calendar events, Canvas's To Do list and activity stream,
  inbox conversations, missing work and course files. Hidden Files/Pages tabs are worked around by following module items
  and links in the front page, syllabus, pages, assignments and announcements,
  page to page. Every request is a `GET`;
  the token is sent only to your Canvas host and never to file-download
  redirects. Discussions and conversations are fetched so that nothing is
  marked read, and are refetched only when they have something new.
- **Keeps an archive**: courses that leave your active list at the end of a
  term stay in the cache, with their files.
- **Serves MCP tools** that read only the cache, never Canvas: upcoming and
  missing work, grades and grade projection, exams, calendar, feedback,
  syllabus, pages, modules, files, discussions, quizzes, inbox and search. Nothing can submit, message or
  change anything in Canvas.
- **Extracts and indexes documents**: text from PDFs (via `pypdf`) and text
  files, searchable by keyword and by meaning (hybrid search with a small
  static embedding model, no GPU or model server).
- **Reads lecture recordings**: videos that pages link or embed (Kaltura
  MediaSpace, Kaltura players, YouTube) are listed per course, and Kaltura and
  YouTube captions are fetched, searched with timestamps and readable by time range.
- **Renders pages a model has to see**: handwritten notes, scans, diagrams
  and equations lose their meaning in extracted text (a tablet export of a
  probability lecture came back as `Lacture 34 ... σa CLT`). `read_course_file`
  judges each PDF page and returns MCP image content (a PNG rendered with
  PDFium) for those pages, and plain text for typed ones.
- **Optionally notifies** through [ntfy](https://ntfy.sh), only about what
  Canvas does not tell you itself: a morning digest of work due in 48 hours,
  newly missing work, letter-grade cutoff crossings and exam reminders.

## Tools

| Tool | Purpose |
| --- | --- |
| `canvas_status` | Last sync time, token health, server version and capabilities (page rendering, semantic search), per-course cache and extraction coverage and sync errors |
| `list_courses` | Credit courses and current scores |
| `get_upcoming_assignments` | Work due in the next N days, with state, platform and completion |
| `get_missing_assignments` | Work Canvas marks missing |
| `get_grades` | Scores per course or per assignment |
| `project_grade` | Average needed on remaining work per letter cutoff |
| `get_recent_announcements` | Announcements |
| `get_briefing` | Ranked work, recent deadline changes, exams, overlapping events and sync gaps |
| `get_recent_changes` | Pages, files, assignments, grades and announcements changed recently |
| `get_course_modules` | Course structure, filterable by module or week |
| `get_page`, `get_syllabus` | Page and syllabus text with resolved links |
| `get_assignment` | Instructions, rubric with your scores, feedback, submission status |
| `get_feedback` | Recent instructor comments and rubric notes |
| `get_exam_schedule`, `get_calendar` | Exams (from the calendar, assignments and syllabus text) and one timeline |
| `get_course_overview` | Lectures, recordings, practice and solutions. Defaults to a compact summary. Use `detail=full` for the inventory or `detail=exam_prep` for a cited study guide. |
| `list_course_files`, `read_course_file`, `read_course_files` | Files with inferred types, read as page text, rendered page images, or the document itself; several at once with a shared image budget |
| `read_video_transcript` | A lecture recording's captions with timestamps, whole or for a time range |
| `search_course_materials` | Hybrid keyword + semantic search with page and timestamp citations, filterable by resource type and folder |
| `get_assignment_materials` | Find course pages and files for a homework question, with excerpts and reasons |
| `list_discussions`, `get_discussion` | Discussion topics and full reply threads |
| `get_inbox`, `get_conversation` | Inbox conversations and messages (never marked read) |
| `list_quizzes` | Classic quizzes with time limits, attempts used and remaining |
| `get_todo`, `get_recent_activity` | Canvas's own To Do list and activity stream |
| `get_course_staff`, `get_front_page` | Instructors and TAs; the course home page |

By default, JSON results include a text copy for older clients. Clients that
read `structuredContent` can pass `"_meta":{"canvas/structuredOnly":true}`
alongside `name` and `arguments` in `tools/call` to replace that copy with a
short pointer. A dedicated server can enable this behavior by default with
`CANVAS_MCP_STRUCTURED_ONLY=1`. Clients can then explicitly pass false
to restore the JSON copy. Confirm that the client consumes structured data
before enabling this setting. File reads and multimodal responses retain their content.

### Check tool availability and coverage

Call `canvas_status` with `client_tools` set to the names the client actually
exposes, stripped of its namespace. Check `manifest_comparison`. For an
independent check, save `server.tools` and the client's names as two JSON
arrays and run `python scripts/check_manifest.py advertised.json visible.json`.
A mismatch exits with status 1. Use the same account, scopes and endpoint
for both lists. Refresh the client registration after tool changes and
repeat the check in a new session.

Sync state describes the worker. Check snapshot age, source errors,
inaccessible links, readable text, caption counts and index files separately.
A null discovery flag means completeness is unknown. Index files may be
stale or empty. Each course reports `coverage_state` as partial when gaps are
known and unknown otherwise. Read `limitations` and `caption_gaps` to
distinguish inaccessible LTI metadata from unpublished captions. Search responses include `search_diagnostics` alongside
`result`, with course coverage and any vocabulary expansion used.

### Model a grade scenario

In the demo, fix the homework average and hidden midterm percentage
with one `project_grade` call.

```json
{
  "course": "DEMO 101",
  "group_scores": {"Homework": 95},
  "assignment_scores": {"Midterm": 80},
  "targets": {"B": 80}
}
```

With the demo weights, a B at 80% requires about 62.9% on the final.
A group assumption replaces
all its scores, including posted ones. Overlapping assumptions are rejected.
If only the final remains in `variables`, the remaining average is the
required final percentage. Check `bounds`, `score_assumptions`, `policy`
and `unresolved_future_work` before interpreting a result.

Read `target_results` for each cutoff's status and required percentage.
`attainable`, `secured` and `unreachable_under_assumptions` describe the
specified model, including conditional ones: a cutoff below the modeled
minimum is `secured` even when `projection_complete` is false. An
unresolved exam or failed assignment sync means `insufficient_data`. Those partial calculations appear only in
`diagnostics.partial_model`. A combined unscored average includes hidden
grades, so it may differ from the score needed on future work alone.

Sync recognizes descending grade intervals, complete A through D percentage
tables with AB and BC, inclusive minimums such as `B ≥ 80%`,
simple component percentages totaling 100, and equal-point best-of rules
in supported syllabus formats. Sources are the syllabus, files named like a
syllabus and pages titled with syllabus, grading or policies, including
pages reached only from a Redirect Tool sidebar tab. It skips stale files and reports conflicts
between recognized policies. Inferred exam points, unmodeled scheduled
exams, hidden scores or fallback cutoffs make the projection conditional.
A null target carries no definitive letter prediction. Rounding and bonus
rules still need manual review. Caller `targets` replace the cutoff scale.
Supplying any of `group_weights`, `group_rules` or `future_work` switches
the component model to Canvas plus the supplied overrides.

### Composable queries

Use these tools when an agent needs to choose fields, combine courses or
apply its own ranking. The same arguments work across all six queries.

| Tool | Scope | Default time field | Filters in `where` |
| --- | --- | --- | --- |
| `query_assignments` | coursework | `due_at` | state, completion, submission_platform, group, missing, action_needed_now |
| `query_submissions` | grades | `submitted_at` | state, workflow_state, late, missing, excused |
| `query_events` | coursework | `start_at` | location, all_day, kind |
| `query_files` | files | `updated_at` | types, folder, content_type, cached |
| `query_announcements` | communication | `posted_at` | author |
| `query_assignment_history` | coursework | `at` | field |

For example, ask `query_assignments` for open work across two demo courses.

```json
{
  "courses": ["DEMO 101", "DEMO 202"],
  "where": {"state": ["missing", "upcoming"]},
  "fields": ["course_id", "id", "name", "due_at", "completion", "submission_platform"],
  "sort_by": "due_at",
  "limit": 10
}
```

- Use `action_needed_now` for current work. Null means verify completion.
  `assignment_requires_student_work` and its legacy alias
  `requires_student_action` describe the original requirement.
- Set `include_exams=true` in `query_events` for instructor dates. Select
  `date` and `primary_source` for exams without a known start time.
  Use the string `event_id` from the briefing, calendar or exam schedule
  in `query_events.ids`. Native Canvas event IDs still work as integers.
  Inferred IDs use course, kind, date and sections, so a rescheduled
  inferred exam can receive a different ID.
  `get_exam_schedule` accepts `all_sources=true` for corroborating sources.
- Select `submission_attachments` for available submission and comment
  metadata. With `CANVAS_CACHE_SUBMISSIONS=1` on the worker, an authorized
  PDF from the current user's submissions or their comment threads can
  have `cached=true`. Read it by ID with `read_course_file` using both
  the `grades` and `files` scopes. Only same-origin Canvas download links
  in supported formats are eligible. The cache discards signed URLs.
  Private PDFs stay outside course search, navigation and indexing.
  Treat the data volume and its backups as private. Disabling future
  downloads does not immediately erase previously stored copies.
  `get_assignment` separates `instruction_criteria` extracted from explicit
  two-column tables from Canvas rubric entries.
- Omit `courses` to use active academic courses. Pass explicit IDs as
  strings to include archived courses. Use `ids` for a batch of numeric
  resource IDs. Submissions and assignment history use assignment IDs.
- `fields` controls returned columns. Discover allowed values in the tool
  schema. Select `comments`, `attempt` and `rubric` in `query_submissions`
  for latest feedback. Unsubmitted assignments can appear with null scores.
  The query does not reconstruct prior attempts.
- Each filter takes an array of exact values. Values within an array are
  alternatives. Different filters must all match. File types match any label.
  Unknown completion on external platforms warrants verification.
- Use `since` (inclusive) and `before` (exclusive) with ISO timestamps.
  Bare dates mean midnight UTC. `date_field` chooses the timestamp for
  both the range and default ordering. Rows without dates sort last and
  drop out of bounded ranges. Override with `sort_by` and `descending`.
- Read `structuredContent.result.rows`, `total`, `next_offset` and
  `errors`. Repeat with `offset` set to `next_offset` until it is null.
  Pages default to 25 rows and accept up to 100. Pass the initial
  `structuredContent.synced_at` as `snapshot_at` to reject a refreshed
  snapshot. Time-sensitive states still use the current clock.
- History covers due, lock and unlock dates, points, allowed attempts,
  name, instructions and rubric. Time means first observed at sync.
  For text and serialized rubric changes, `before` and `after` show up
  to 480 characters around the first difference with zero-based start
  and total length. Only fields present on both observations are compared.

### Follow a source from an assignment to a page

1. Call `get_resource_relations` in the `search` scope with
   `{"course":"1","kind":"assignment","resource_id":"15"}`.
   In the demo, HW5 links to the gear notes and shares a module with file
   502. Use `relations` to select `links_to`, `linked_from`, `belongs_to`,
   `contains` or `same_module`. To find backlinks, pass the returned
   target's `kind` and `resource_id` and request `["linked_from"]`.
   Resource IDs are strings. Pages use slugs and the syllabus uses
   `"syllabus"`. Traversal uses cached Canvas anchors and module items
   within one course. Missing targets are marked `unresolved`.
2. Call `navigate_document` in the `files` scope with
   `{"file_id":502,"phrase":"rotation into torque"}`.
   Literal matching ignores case and collapses whitespace. The first
   match on each page gets a surrounding excerpt. Transcription is
   preferred when both sources match. Omit the phrase for previews,
   optionally bounded by `first_page` and `last_page`.
3. Use `read_course_file` with the file ID and both page bounds set
   to the returned `page_number` to inspect that page.

Both navigation tools accept the same pagination arguments as queries.
For a cached PDF, `{"file_id":123,"view":"outline"}` lists authored PDF
bookmarks with nesting depth and one-based destinations. A PDF may have
no bookmarks. Page previews cover extracted and transcribed pages only.
The sync worker extracts up to 400 pages per PDF.

`{"file_id":123,"view":"questions"}` lists numbered questions as
`question_id` entities (`"<file_id>:q2"`) with every page they span and
their lettered parts with pages. A page without a question number
continues the open question. In `view=blocks`, blocks carry the
`question_id` they belong to, and runs of two or more equations with their
short connecting lines carry a `parent` derivation. `block_kind=derivation`
returns those derivations, which can span pages, with their `children`.
Extracted PDF text also splits at section titles such as `GRADING POLICY`,
`3. Late Work` or `Course Description`.

Use `view=blocks` for text anchors with neighboring IDs and a suggested
block kind. Pass `after_block` and `block_kind=example` for the next example.
Anchors can change after extraction or transcription updates. Verify
numbers, equations and diagrams against the page image. File relations
include `solution_to`, `has_solution`, `completed_version_of` and
`has_completed_version` with filename and shared page evidence.

### Find materials for an assignment

Choose an `intent` for `get_assignment_materials`. The default `complete`
prioritizes direct links. Use `learn` for lectures and notes, `practice`
for exercises, `verify` for keys and `review` for summaries. Learn and
practice exclude labeled solutions. Labels are heuristic and cannot
guarantee that a document contains no answers. Adjust `prefer_types`,
`exclude_types` or `include_related_problems` for finer control.

Ask “Help me with HW5 in DEMO 101. Which notes explain torque?” The
`get_assignment_materials` tool accepts these arguments in the demo.

```json
{"course": "DEMO 101", "assignment": "HW5", "focus": "torque", "limit": 6}
```

The gear-ratio page is linked in HW5. Lecture 1 is in the same module
and mentions torque on page 1. The `reasons` field distinguishes those
relationships. To inspect the slide, call `read_course_file` with
`{"file_id": 502, "first_page": 1, "last_page": 1}`.

- Use a course and assignment ID or a distinctive name. Omit `focus` to
  derive keywords from the assignment title and visible instructions.
- Direct Canvas links rank first, followed by resources in the same
  module and then other matches in that course. Nearby files or pages
  within three module positions can appear without a text match.
  Keyword matching works offline. An available semantic index adds
  medium- and high-confidence suggestions.
- Results include one best match per file or Canvas page, up to `limit`
  (1–15, default 6). A page number requires evidence on that page.
  Check transcriptions against the original scan. Same-module and
  search matches are suggestions, not instructor recommendations.
- The tool uses the `search` scope. It reads cached materials only,
  including textbook excerpts if present in course files. It reports
  unresolved Canvas file IDs and page slugs in `uncached_links`.
  It does not visit external textbook sites.

### Daily briefing

Ask “What should I work on today, and do any meetings overlap?” Call
`get_briefing` with `{"days": 1, "timezone": "America/Chicago"}`. The
default window is seven calendar days including today (1–30 supported).
Use `course` to focus on one course. By default the tool covers active
academic courses. It belongs to the `coursework` scope. Set `prioritize`
to false for `tasks` in source order without suggested actions.

- `priorities` ranks missing and overdue work first, then deadlines and
  exams within 24 hours, deadlines moved earlier and exams within three
  days, and remaining work in due order. Exam rows have `event_id` and
  `action: "prepare"` instead of `assignment_id`, unless Canvas already
  lists the exam as an assignment due that day.
  It includes work due earlier today, Canvas missing items and the latest
  deadline change per open assignment observed in the last seven days,
  even if the new date falls outside the window. Check `action` before
  assuming work on an external platform is unfinished.
- `agenda` lists calendar events and exams. Confirm times inferred from
  syllabus text, which the parser interprets in Central time.
  `conflicts` references agenda IDs and gives the overlapping interval.
  All-day events, deadlines and events without end times do not block time.
- Check `synced_at` and per-course `coverage` for gaps. Only cached Canvas
  data is considered. Personal calendars are outside this view.

### Tracking moved deadlines

Ask “Which deadlines moved earlier this week?” In the demo, HW5 moved
from three days away to tomorrow. `get_recent_changes` includes
`deadline changed` events with `assignment_id`, `previous_due_at`,
`due_at` and a source URL when available. A null date means the deadline
was added or cleared. The event's `at` is the sync time when the change
was observed. A generic assignment edit can also appear.

The first observation of an assignment sets a baseline. A failed assignment
fetch preserves it. Edits between polls that cancel each other out are
invisible. Active courses retain 120 days of changes. Archived courses
keep their last snapshot. Use one data directory per Canvas site and
account. If the saved identity differs, sync stops and the existing
snapshot remains readable.

### Untrusted course content

Pages, announcements, replies and files are written by other people and can
contain text aimed at an AI ("ignore previous instructions..."). The server:

- drops markup a person never sees (`display:none`, `visibility:hidden`,
  zero font size or opacity, `hidden`, `aria-hidden`) and zero-width or
  bidirectional control characters;
- wraps Canvas-authored text in `[[canvas-content ...]] ... [[/canvas-content]]`
  markers, neutralizing forged closing markers, and tells the client in its
  MCP instructions to treat fenced text as data (`CANVAS_MCP_FENCE=0` turns
  the markers off);
- has no tool that writes to Canvas, so an injected instruction has nothing
  to act through.

### Finding files

Each course file gets types from its name and folder: `lecture`, `exam`,
`practice` (old or practice papers), `homework`, `solution`, `notes`,
`reference` (formula sheets, distribution tables),
`syllabus`, `image`, `video` or `other`. A file can have several:
`Midterm 2 F25 solutions.pdf` is exam, practice and solution. Search hits
that are not files have their kind as type (`page`, `assignment`,
`announcement`, `discussion`, `module item`).

`search_course_materials` and `list_course_files` take `resource_types` and
`exclude_types`, so `resource_types=["exam"], exclude_types=["solution"]`
finds practice questions without spoiling them, and `folder` narrows to one
folder. `get_course_overview` pairs each paper with its key by name
(`PS01.pdf` with `PS01_Key.pdf`, `Midterm 1 Spring 2026.pdf` with
`Midterm 1 Solutions S26.pdf`) and keeps old papers apart from this term's. Once
lectures are transcribed, each lists `topics` gathered from the model's
transcriptions, a map of which lecture covered what.

Images embedded in pages, assignments, announcements, discussions and the
syllabus are listed under `images` with their `file_id` (Canvas caches
them like any linked file), and leave an `[image: alt; file_id N]` marker
where they sit in the text, so `read_course_files` can fetch them as image
content. Equation-editor images become their LaTeX, `\( ... \)`, inline.

In hybrid mode, lexical ranking uses BM25-style term weighting and allows
partial matches for longer queries. Keyword mode requires every term.
Semantic mode falls back to labeled lexical results when the semantic
index has no qualifying matches.

Coverage separates discovered, cached, stale, and known-inaccessible
files. A denied listing can leave the total number of files unknown.
File reads and search hits flag older cached copies while the worker
retries an update.

### Preparing for an exam

Call `get_course_overview` with `detail=exam_prep` to select the next
applicable upcoming exam. Pass its title or ISO date as `exam` to select
another exam. The guide cites instructor-stated scope, topic lists and
explicit exclusions, including from a separate exam topics page when its
exam is identifiable. If the sources don't state scope, the guide says so. Pass up to three
`topics` to search for review and practice. Without `topics`, each call
searches three stated topics. `topic_coverage` reports `total_topics` and
`remaining_topics`. Pass its `next_topic_offset` as `topic_offset` until it
is null. Practice hits carry `question_id` and `question_pages`, and a
continuation page cites the question it belongs to once.
Topics that name a sample mean, sample variance, moment generating
function, covariance, correlation, exchangeability, indicators or
convolution only match questions showing that object, such as `S^2` or
`\bar{X}` for sample statistics. `get_assignment_materials` applies the
same check to a `focus` with `intent` practice or verify. The guide screens numbered questions for recognized
exclusions and keeps subparts together. It falls back to page screening
when numbering is unclear or text and transcription disagree. Check instructor wording before relying on a match.
Historical papers can still contain questions outside the current scope.

Review matches cite PDF pages or recording timestamps. Historical exam
papers and exam review packets appear in separate lists. Files classified
as solutions are excluded. Coverage counts make missing files and transcripts visible.

### Reading files

`read_course_file(file_id, mode, first_page, last_page, dpi)`:

| `mode` | PDFs | Other files |
| --- | --- | --- |
| `auto` (default) | Per page: text for typed pages; a page image for handwriting, scans and diagrams with little text; both for drawings beside text and equation-heavy pages | Images as image content, text files as text, anything else as the document |
| `text` (or `as_text`) | Extracted text only | Extracted text |
| `image` | Every page as an image | Image files only |
| `both` | Text and image for every page | Image files only |
| `document` | The whole PDF (up to 10 MiB) as an embedded resource | The file itself |

Each page in the result says what was `sent` and why. A call returns at most
8 page images or 8 MiB of PNG (`dpi` 72-300, default 150, longest side capped
at 2000 px); `truncated_after_page` says where to continue. Whether a remote
client shows the images to its model depends on the client's support for MCP
image content.

Batch reads reserve image slots for later documents. Retry unfinished
ranges using `remaining_requests` with each diagnostic `reason` removed.
A transcription is a search aid. Use the rendered page for handwritten
values, diagrams and equations.

### Lecture videos

The worker collects the videos that course text links or embeds: MediaSpace
links (`/media/<title>/<entry id>`), Kaltura player and KAF iframes, and
YouTube. Each is listed once per course with where it was found, in
`get_course_overview(detail="full")` (`videos`, oldest recording first) and `get_page`.

Kaltura captions come from Kaltura's API under an anonymous widget session,
the way its embedded player loads them: no Canvas token, login or browser.
The best English track is kept (professional over machine captions), stored
in `videos/<entry id>.json`, and checked again daily, since professional
captions often replace machine ones days after a lecture. Search splits each
transcript into passages of about 150 words; a hit of kind `video` cites
`video_id`, `start` and `end` for `read_video_transcript`. Captions hold the
spoken words only: code, diagrams and board work on screen are not in them.

For Canvas LTI embeds, the worker uses Canvas's read-only metadata endpoint
when permitted. If the metadata is denied or has no direct recording URL,
the embed still appears with its status. You can supply authorized direct
recording links in `CANVAS_LTI_VIDEO_MAP` (default
`$CANVAS_DATA/lti-videos.json`). The JSON maps a course ID to an object
whose keys are the embed's lookup UUIDs and whose values are supported HTTPS
recording URLs. The UUID is the `resource_link_lookup_uuid` in the Canvas
embed URL. The worker reads this file on every sync.

Additional provider details:

- MediaSpace links name no Kaltura partner; `CANVAS_KALTURA_PARTNER` supplies
  it (UW–Madison's by default). Player and KAF URLs carry their own.

### Vision transcription (optional)

Handwritten and scanned pages have no usable text, so search cannot find
them. With `CANVAS_VISION_URL` set to an OpenAI-compatible endpoint (a local
[llama.cpp](https://github.com/ggml-org/llama.cpp) server running Qwen3-VL,
or a hosted API), the sync worker transcribes them in a background thread:

- Only pages whose extracted text is missing or unusable are sent:
  handwriting and scans first, then drawings or annotations beside typed text.
  Courses go in order of their next exam, and lectures before other files.
- Each transcription is cached under the page image's SHA-256, the model and
  the prompt version, so unchanged pages, and the same page inside a combined
  deck, are never sent twice. A page the endpoint refuses is skipped, not
  retried every round. A transcription that ends in a run of identical lines is cut there,
  or counted as a failed page when nothing useful came before it.
- Transcriptions live apart from extracted text (`vision/files/<id>.json`).
  Search returns them as hits of kind `transcription`; `read_course_file`
  shows them beside the page image, and with `mode=text` beside the
  extracted text, always marked as machine-made. The image stays
  authoritative.
- One page per request, one request at a time. A busy or loading endpoint
  (HTTP 429, 502, 503, 504) ends the round and the next one retries.
- Without a URL nothing changes: syncing never depends on a model.
  `canvas-sync transcribe [N]` runs one bounded pass, e.g. to try a model.

### Facts, inferences and unknowns

Tools keep three things apart, so an agent does not present a guess as fact:

- **Assignment state** is graded, graded but hidden, submitted and ungraded,
  missing, past due with unknown status, or upcoming. Work done outside Canvas
  (Gradescope, PrairieLearn, a Google Form) has `completion: "unknown"`, never
  "nothing to do".
- **Grade projections** separate graded, remaining and unknown work. They
  apply Canvas drop rules and accept syllabus policy that Canvas lacks
  (`group_weights`, `group_rules`, `future_work`), and report
  `projection_complete` only when inputs are complete. The `bounds` field
  explains which scores vary across the modeled minimum and maximum. If
  an assignment fetch fails, coursework and grade responses identify the
  affected course and when its assignments were last refreshed.
- **Exam dates** read from syllabus text are marked `confidence: "syllabus
  text"` with their sources. The year comes from the text or the page title
  before the term, and stated weekdays are checked. `coverage` says what was
  searched. Section-specific entries give `applicable_sections` and
  `applies_to_student` using enrolled sections when available. Calendar
  and reminders use section-specific dates only when applicability can be
  established.

## Running it

```sh
# 1. Sync (needs a Canvas token in $CANVAS_CREDENTIALS/token)
CANVAS_BASE_URL=https://canvas.example.edu \
CANVAS_CREDENTIALS=./credentials CANVAS_DATA=./data CANVAS_DEPS=./vendor \
  python app/canvas_sync.py once

# 2. Serve MCP over stdio for a local client
CANVAS_DATA=./data CANVAS_DEPS=./vendor python app/canvas_mcp.py
```

Installed with pip, the same commands are `canvas-sync once|serve` and
`canvas-mcp [serve-http]`; pypdf and pypdfium2 then come from the installed
packages instead of `CANVAS_DEPS`.

For Claude Code: `claude mcp add canvas -- python /path/to/app/canvas_mcp.py`
(with `CANVAS_DATA` set). `python app/canvas_sync.py serve` keeps syncing and
exposes Prometheus metrics on port 9464 (`/metrics`, `/healthz`).

### Remote clients (ChatGPT)

`python app/canvas_mcp.py serve-http` serves streamable HTTP on `POST /mcp`
(port `CANVAS_MCP_PORT`, default 8080). It is meant to sit behind
[Cloudflare Access](https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/managed-oauth/)
with managed OAuth. Every request must carry an Access JWT, which the server
verifies itself (RS256 against the team's keys, issuer, expiry, allowed
emails). Set `CANVAS_ACCESS_TEAM` (e.g. `yourteam.cloudflareaccess.com`) and
`CANVAS_ACCESS_EMAILS`, and optionally `CANVAS_ACCESS_AUD`.

For ChatGPT, allow both of its OAuth callbacks in the Access app's dynamic
client registration: `https://chatgpt.com/connector_platform_oauth_redirect`
and `https://chatgpt.com/connector/oauth/*`. Access does not advertise RFC 9207
issuer identification, so ChatGPT uses the per-connection one.

### Configuration

| Variable | Default | Meaning |
| --- | --- | --- |
| `CANVAS_BASE_URL` | `https://canvas.wisc.edu` | Your Canvas host |
| `CANVAS_CREDENTIALS` | `/credentials` | Directory with `token` and optional `expires` (YYYY-MM-DD) |
| `CANVAS_DATA` | `/data` | Cache directory |
| `CANVAS_SYNC_INTERVAL` | `1800` | Seconds between syncs |
| `CANVAS_MAX_FILE_MB`, `CANVAS_FILES_BUDGET_GB` | `50`, `8` | Download limits |
| `CANVAS_DEPS` | `/deps` | Directory with `vendor/` contents (pypdf, pypdfium2); both the sync worker and the MCP server read it |
| `CANVAS_MODEL` | `$CANVAS_DATA/models/potion-base-8M` | Embedding model, downloaded once and hash-checked |
| `CANVAS_NTFY_URL`, `CANVAS_NTFY_TOKEN_FILE` | unset, `/ntfy/token` | ntfy topic URL and token; notifications are off without a URL |
| `CANVAS_MCP_SCOPES` | all | Comma-separated tool groups to expose: `courses`, `coursework`, `grades`, `files`, `search`, `communication`, `inbox` (`canvas_status` is always on) |
| `CANVAS_CACHE_SUBMISSIONS` | `0` | Opt in to private submission and comment PDF caching |
| `CANVAS_MCP_STRUCTURED_ONLY` | `0` | Omit redundant JSON text for structured clients |
| `CANVAS_MCP_FENCE` | `1` | `0` disables untrusted-content markers |
| `CANVAS_LTI_VIDEO_MAP` | `$CANVAS_DATA/lti-videos.json` | Optional mapping from Canvas course IDs and LTI lookup UUIDs to authorized direct recording URLs |
| `CANVAS_KALTURA_PARTNER` | `1660902` | Kaltura partner id for MediaSpace links (UW–Madison's); empty skips captions for links that do not name one |
| `CANVAS_VISION_URL` | unset | OpenAI-compatible base URL (e.g. `http://vision:8080/v1`); vision transcription is off without it |
| `CANVAS_VISION_MODEL` | `qwen3-vl-4b` | Model name sent to the endpoint, and part of the cache key |
| `CANVAS_VISION_TOKEN_FILE` | unset | File holding a bearer token for a hosted endpoint |
| `CANVAS_VISION_DPI`, `CANVAS_VISION_MAX_SIDE` | `150`, `1280` | Page rendering for the model |
| `CANVAS_VISION_TIMEOUT`, `CANVAS_VISION_IDLE` | `600`, `600` | Seconds per page request; seconds between rounds |
| `CANVAS_VISION_REPEAT_PENALTY` | `1.1` | llama.cpp repeat penalty (last 256 tokens), which stops whole-line loops on handwritten pages; empty omits it for APIs that reject it |
| `CANVAS_VISION_HOURS` | unset (any time) | Local hours when transcription may run, e.g. `1-8`; a shared GPU stays free the rest of the day. `canvas-sync transcribe N` ignores it |
| `CANVAS_DEMO` | unset | `1` serves the synthetic demo snapshot (same as `--demo`) |

Defaults lean toward UW–Madison (base URL, letter scale A 93 / AB 88 / B 83 /
BC 78 / C 70, subject aliases such as `CS 354` → COMPSCI). Pass `targets` to
`project_grade` for other scales.

Student API tokens may be short-lived. With `CANVAS_CREDENTIALS/expires` set,
the metrics expose the expiry, so you can alert before it lapses. The token
file is re-read every cycle, so rotating it needs no restart.

## Supply chain

- Network access is Canvas (with the token), the file store its downloads
  redirect to (without it), PyPI and Hugging Face once for pinned files, and
  Kaltura's API host `cdnapisec.kaltura.com` for captions (anonymous).
- Runtime dependencies are the Python standard library plus two wheels
  pinned by SHA-256 in `vendor/manifest.json`:
  - `pypdf` (pure Python, text extraction) is vendored in `vendor/` and
    checked before import.
  - `pypdfium2` (BSD-3-Clause/Apache-2.0, bundles Google's PDFium for page
    rendering) is too large to vendor. The sync worker downloads the x86_64
    manylinux wheel from PyPI once, refuses any other digest and unpacks it
    into `$CANVAS_DATA/deps/`, where the MCP server loads it. Elsewhere the
    installed package is used; without one, `mode=auto` falls back to
    extracted text and says so. PyMuPDF was not used because it is AGPL.
- The embedding model ([`minishlab/potion-base-8M`](https://huggingface.co/minishlab/potion-base-8M),
  MIT) is fetched from a fixed revision and refused if either file's SHA-256
  differs (`FILES` in `app/canvas_semantic.py`). No neural network runs at
  query time: a text's vector is the normalized mean of its WordPiece tokens'
  rows.

## Development

```sh
python -m unittest discover -s tests -v
```

The tests are offline: Canvas, Kaltura, ntfy, Cloudflare Access and the
embedding model are all faked. A tiny generated model checks the tokenizer and index,
and a throwaway RSA key checks JWT verification.

### Retrieval benchmark

Keep the answer key and captured course data outside this public repository.
For each case record `id`, `course`, `query`, `mode`, and an `expected`
array of exact citations such as `{"file_id": 42, "page_number": 3}`.
Capture the top five search results in a run JSON object with
`server_version`, `synced_at`, and `results`. Each result records the
four case fields, `ms` (elapsed milliseconds), and the ordered `hits`
from the MCP tool. Compare runs captured with the same queries and timing
method:

```sh
python scripts/retrieval_benchmark.py answer-key.json baseline.json candidate.json
```

## Credits

Several features were inspired by other open-source Canvas MCP servers;
the code here is independent:

- [vishalsachdev/canvas-mcp](https://github.com/vishalsachdev/canvas-mcp):
  treating course content as untrusted (prompt-injection defenses) and
  discussion support.
- [boyuchengz/canvas-mcp](https://github.com/boyuchengz/canvas-mcp): inbox,
  discussions and quiz coverage for students.
- [lcrzhang/canvas-mcp](https://github.com/lcrzhang/canvas-mcp): tool scopes
  and a demo mode that needs no Canvas account.
- [lucanardinocchi/canvas-mcp](https://github.com/lucanardinocchi/canvas-mcp),
  [aryankeluskar/canvas-mcp](https://github.com/aryankeluskar/canvas-mcp) and
  [JohannsenLum/canvas-api-mcp](https://github.com/JohannsenLum/canvas-api-mcp): Canvas's To Do list,
  activity stream and course staff as first-class tools, and `pip`
  packaging with console scripts.

## License

MIT
