# Canvas MCP roadmap

The server gathers evidence and performs reproducible calculations. The
agent combines that evidence with the student's goals, calendar and preferences.

## 0.9 · Grading and retrieval precision

The development build recognizes percentage tables, separates partial
projections, and links inferred exams across tools. Practice screening now
uses numbered questions when available. Tutoring intent affects material
ranking. Private PDF caching and structured-only responses are opt-in.

Before release, verify the updated schemas through the client, confirm
private PDF handling with an authorized test account, and evaluate question
boundaries on mixed-layout exams. Access-denied recordings need an authorized
source of metadata or a mapping to an accessible recording.

## 0.8.0 · Reliability and integration

The release connected grading policies, exam schedules, assignment status,
search evidence and document navigation. The refreshed client exposed all
40 tools in the follow-up review. Use `scripts/check_manifest.py` to compare
inventories and run the sanitized regressions in `tests/test_v08.py`.

## 0.7.0 · Composable access

- Six scoped queries share one contract for filters, projection, ordering,
  batch IDs and pagination. The server parses rich content on demand.
- Resource traversal connects assignments, modules, pages, announcements,
  syllabi and files. Explicit links and module proximity stay distinct.
- Document navigation exposes authored PDF bookmarks and literal phrase
  matches with source pages. Agents can inspect those pages using the
  existing text and image readers.
- Assignment history preserves changes to eight fields over 120 days.
  The grades scope exposes latest submission details and rubric feedback.
- Briefings can return tasks without priority ranking. Assignment material
  suggestions include their evidence. Both shortcuts remain available.

## Next · Retrieval quality and history

1. Measure retrieval on a labeled set of assignments with known supporting
   pages. Include same-title files, duplicate decks, formulae and scans.
   Track top-three recall, correct page citations and wrong-course matches.
   Compare keyword, semantic and module-assisted rankings on the same set.
2. Extend history to page edits, announcement revisions, exam locations and
   rubric criteria. Add replay cursors, retention boundaries and explicit
   coverage gaps. Test outages, dropped permissions and sync restarts.
3. Track submission attempts and feedback revisions separately within the
   grades scope. Evaluate what Canvas actually returns for resubmissions,
   hidden grades and external tools before inferring attempt history.
4. Extend graph coverage to embedded media, discussions and linked sections.
   Keep inferred similarity edges independently filterable from Canvas links.

## Next · Academic evaluation

- Build a private 50–100 question benchmark with expected facts and source
  pages, forbidden suggestions, tool-call limits and serialized size budgets.
  Reserve unseen courses and question formulations for release evaluation.
- Connect cited definitions, equations, examples and assessment questions
  through shared concepts. Record evidence before claiming a prerequisite.
- Extend navigation to layout regions and subquestions. Keep manual review
  for rounding, bonus points and unsupported grading scales.

## Later · Computation and scale

- Compare multiple score scenarios against the grade projection engine.
  Return assumptions and sensitivity to drop rules and unknown scores.
- Measure snapshot load time, graph traversal cost, history growth and
  response size on multi-term fixtures before adopting persistent indexes.
- Explore opt-in notifications for earlier deadlines with replay protection.
  Keep study planning and tutoring workflows in agent instructions so they
  can incorporate commitments and preferences outside Canvas.
