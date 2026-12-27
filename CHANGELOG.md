# Release notes

## 0.10.3

- Fix a sort key type that Pyright rejects in the calendar timeline.

## 0.10.2

- Keep link URLs intact in page, assignment and syllabus text. Start an exam
  range such as `11:30-1:30 PM` in the morning, order the calendar timeline by
  instant, and project grades when a drop rule discards a bonus score.
- List date-only exams in `query_events` date ranges.
- Retry a failed conversation, discussion or YouTube caption fetch on the next
  sync and keep the cached content meanwhile.
- Keep same-titled documents from different courses apart in semantic search.
- Band grade alerts by the course's syllabus cutoffs and skip makeup exams in
  reminders.
- Answer an unexpected tool failure with an error result instead of ending the
  server.

## 0.10.1

- Fix a possibly unbound variable that Pyright rejects in exam-prep citations.

## 0.10.0

- Follow Redirect Tool sidebar tabs to pages nothing else links, such as
  CS 400's "Policies and Grading". Read grading policy from pages titled
  with syllabus, grading or policies.
- Group exam questions across pages with lettered parts (`view=questions`,
  `question_id`). Group multi-equation derivations as parent blocks and
  split typed PDF text at section titles.
- Page through every instructor-stated exam topic with `topic_offset` and
  `topic_coverage`. Match named statistics and methods by their notation,
  not shared words.
- Report `secured` targets in conditional projections. Add exams within
  three days to briefing priorities. Limit ID lookup errors to the courses
  involved. Explain the content fence once per response.

Upgrade both processes and run a sync to discover sidebar pages and refresh
policies. Refresh client schemas for `topic_offset` and `view=questions`.
Exam priorities have `event_id` instead of `assignment_id`.

## 0.9.0

- Recognize supported percentage and minimum-cutoff tables. Move incomplete
  calculations into diagnostics and return per-target statuses.
- Add material intent, question-level screening, better reference detection
  and separate display equation blocks.
- Share string event IDs and support mixed ID queries. Scope lookup errors
  to relevant sources and report transcript gaps separately from sync health.
- Support opt-in private submission PDF caching and server-wide structured
  responses. Both options are off by default. Refresh client schemas on upgrade.

## 0.8.0

- Added client manifest comparison and independent installed-server checks.
- Cached supported syllabus policies with citations. Grade scenarios accept
  assignment and group percentages and flag unresolved scheduled exams.
- Separated original work requirements from current action. Added instructor
  criteria, homework platform evidence and submission attachment metadata.
- Preserved exam locations and primary sources across calendars and briefings.
  Use `all_sources=true` on the exam schedule for full evidence.
- Changed the overview default to compact. Request `detail=full` for all
  resources. Grouped lecture variants and added evidence for file relations.
- Added text block navigation, batch continuations, search diagnostics,
  role-aware ranking, limited probability vocabulary expansion and practice
  page screening for recognized exclusions.
- Added optional structured-only JSON responses. Existing clients still get
  text copies unless they opt in.

Upgrade both processes and run a sync to populate policy and attachment
metadata. Refresh client tool definitions and compare the visible inventory
against `canvas_status.server.tools`. No new tool names or scopes are required.

## 0.7.0

Eight new tools let an agent query selected fields, follow source links and
open the supporting passage. See the [usage guide](README.md#composable-queries)
for arguments, scope names and examples.

- Added six scoped queries, resource relationships and document navigation.
- Added assignment history for changed deadlines, access dates, points,
  allowed attempts, titles, instructions and rubrics. Current submission
  attempt numbers are cached when Canvas provides them.
- Added deadline evidence to recent changes, assignment study materials and
  a briefing with optional prioritization.
- Restricted token-bearing requests to the configured HTTPS origin.
  Sync refuses to merge accounts or sites when saved identities differ.
  Failed downloads preserve the previous copy. Text extraction records
  with a mismatched version are ignored.
- Added stricter handling for malformed MCP requests. New composable tools
  reject unsupported fields and filters.

### Upgrade

Install the updated package in both sync and MCP environments, restart them
and refresh your client's tool list. Existing snapshots remain readable.
Keep one data directory per site and user. If identity changes, the worker
leaves the prior snapshot in place, so switch both processes to the new
directory before serving another account.

Existing scope names include their new tools automatically. Review the
scope table before rolling out to a restricted deployment. No new tokens,
database migration or additional runtime dependencies are required.
History cannot reconstruct edits made before the saved baseline or changes
that cancel out between polls. PDF text search is limited to indexed pages.
