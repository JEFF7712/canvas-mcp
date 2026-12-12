# Canvas MCP roadmap

The server gathers evidence and performs reproducible calculations. The
agent combines that evidence with the student's goals, calendar and preferences.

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

## Later · Computation and scale

- Compare multiple score scenarios against the grade projection engine.
  Return assumptions and sensitivity to drop rules and unknown scores.
- Measure snapshot load time, graph traversal cost, history growth and
  response size on multi-term fixtures before adopting persistent indexes.
- Explore opt-in notifications for earlier deadlines with replay protection.
  Keep study planning and tutoring workflows in agent instructions so they
  can incorporate commitments and preferences outside Canvas.
