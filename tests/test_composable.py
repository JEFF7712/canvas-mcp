"""Public MCP contracts introduced in 0.7."""

import datetime as dt
import importlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
mcp = importlib.import_module("canvas_mcp")
demo = importlib.import_module("canvas_demo")
sync = importlib.import_module("canvas_sync")
NOW = dt.datetime(2026, 11, 29, 18, tzinfo=dt.UTC)


class ComposableTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = demo.prepare(Path(temporary.name), NOW)
        self.server = mcp.Server(self.root, clock=lambda: NOW, deps=ROOT / "vendor")
        self.snap = self.server.snapshot()
        self.c = self.snap["courses"][0]

    def invoke(self, tool, **args):
        (self.root / "snapshot.json").write_text(json.dumps(self.snap))
        return mcp.handle(
            self.server,
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": tool, "arguments": args},
            },
        )["result"]

    def call(self, tool, **args):
        result = self.invoke(tool, **args)
        self.assertFalse(result.get("isError"), str(result)[:400])
        structured = result["structuredContent"]
        self.assertEqual(json.loads(result["content"][0]["text"]), structured)
        return structured["result"]

    def test_briefing_without_priorities(self):
        result = self.call("get_briefing", prioritize=False)
        self.assertNotIn("priorities", result)
        self.assertTrue(result["tasks"])
        self.assertTrue(all("action" not in task for task in result["tasks"]))

    def test_projection_defers_html_parsing(self):
        from unittest.mock import patch

        with patch.object(
            mcp.data, "work_status", wraps=mcp.data.work_status
        ) as status:
            self.call("query_assignments", fields=["id", "state"])
            status.assert_not_called()
            self.call("query_assignments", fields=["id", "completion"], limit=1)
            status.assert_called_once()

    def test_multi_course_filters_projection_and_time_bounds(self):
        result = self.call(
            "query_assignments",
            courses=["1", "DEMO 101", "2"],
            where={
                "state": ["missing", "upcoming"],
                "completion": ["unknown", "not_done"],
            },
            fields=["course_id", "id"],
            since="2026-11-30T17:59:00-06:00",
            before="2026-12-01T23:59:00Z",
        )
        self.assertEqual(result["rows"], [{"course_id": 1, "id": 15}])
        result = self.call(
            "query_assignments", ids=[32, 15], descending=True, fields=["id"]
        )
        self.assertEqual(result["rows"], [{"id": 32}, {"id": 15}])

    def test_paging_ties_null_last_and_refresh(self):
        self.c["calendar"] = [
            {"id": i, "title": "Lab", "start_at": at}
            for i, at in [
                (6, None),
                (3, "2026-11-30T00:00:00Z"),
                (1, "2026-11-29T18:00:00-06:00"),
            ]
        ]
        args = {
            "limit": 2,
            "descending": True,
            "fields": ["id"],
            "snapshot_at": self.snap["synced_at"],
        }
        a = self.call("query_events", **args)
        self.assertEqual(a["rows"], [{"id": 1}, {"id": 3}])
        b = self.call("query_events", offset=a["next_offset"], **args)
        self.assertEqual(b["rows"], [{"id": 6}])
        self.assertIsNone(b["next_offset"])
        self.snap["synced_at"] = "2026-11-30T00:00:00Z"
        self.assertTrue(self.invoke("query_events", **args)["isError"])

    def test_missing_only_and_archived(self):
        self.c["errors"] = {"assignments": "HTTP 503"}
        self.c["assignment_groups"] = []
        self.snap["courses"][1]["archived"] = True
        result = self.call("query_assignments", where={"missing": [True]})
        self.assertEqual(result["rows"][0]["id"], 14)
        self.assertEqual(result["errors"]["1"], self.c["errors"])
        self.assertEqual(self.call("query_assignments")["total"], 1)
        self.assertEqual(self.call("query_assignments", courses=["2"])["total"], 2)

    def test_submissions_feedback_and_permissions(self):
        a = self.c["assignment_groups"][0]["assignments"][0]
        a["submission"]["attempt"] = 2
        a["feedback"] = {
            "comments": [{"comment": "staff comment"}],
            "rubric": {"a": {"comments": "staff note", "points": 2}},
        }
        a["rubric"] = [{"id": "a", "description": "Diagram"}]
        [row] = self.call(
            "query_submissions", ids=[11], fields=["attempt", "rubric", "comments"]
        )["rows"]
        self.assertEqual(row["attempt"], 2)
        self.assertEqual(row["rubric"][0]["earned"], 2)
        self.assertTrue(
            row["comments"][0]["comment"].startswith((mcp.FENCE_OPEN, mcp.FENCE_SHORT))
        )
        self.server = mcp.Server(self.root, scopes={"coursework"})
        self.assertTrue(self.invoke("query_submissions")["isError"])
        self.assertTrue(self.invoke("query_assignments", fields=["score"])["isError"])

    def test_invalid_arguments_fail_closed(self):
        for bad in [
            {"fields": ["local_path"]},
            {"offset": -1},
            {"limit": True},
            {"limit": 101},
            {"courses": []},
            {"where": {"state": ["unknown"]}},
            {"where": {"missing": [1]}},
            {"before": "bad"},
            {"since": "2026-11-30", "before": "2026-11-29"},
            {"feilds": ["id"]},
        ]:
            with self.subTest(bad=bad):
                self.assertTrue(self.invoke("query_assignments", **bad)["isError"])

    def test_file_labels_and_announcement_body(self):
        [file] = self.call(
            "query_files",
            where={"cached": [True], "types": ["lecture"]},
            fields=["id", "url"],
        )["rows"]
        self.assertEqual(file["id"], 502)
        [post] = self.call("query_announcements", fields=["body"])["rows"]
        self.assertIn(mcp.FENCE_OPEN, post["body"])

    def test_graph_round_trip(self):
        args = {"course": "1", "kind": "assignment", "resource_id": "15"}
        [page] = self.call("get_resource_relations", relations=["links_to"], **args)[
            "rows"
        ]
        self.assertEqual(page["resource_id"], "gear-notes")
        [source] = self.call(
            "get_resource_relations",
            course="1",
            kind="page",
            resource_id=page["resource_id"],
            relations=["linked_from"],
        )["rows"]
        self.assertEqual(source["resource_id"], "15")
        [module] = self.call(
            "get_resource_relations", relations=["belongs_to"], **args
        )["rows"]
        children = self.call(
            "get_resource_relations",
            course="1",
            kind="module",
            resource_id=module["resource_id"],
        )["rows"]
        self.assertEqual([r["position"] for r in children], [1, 2, 3])
        self.assertEqual(children[1]["resource_id"], "502")

    def test_announcement_backlink_from_front_page(self):
        self.c["front_page"]["body"] = (
            '<a href="/courses/1/discussion_topics/601">Exam results</a>'
        )
        [link] = self.call(
            "get_resource_relations", course="1", kind="announcement", resource_id="601"
        )["rows"]
        self.assertEqual(
            (link["resource_id"], link["relation"]), ("home", "linked_from")
        )

    def test_links_reject_foreign_and_hidden_references(self):
        self.c["syllabus_html"] = (
            '<a href="https://other.edu/files/502">foreign</a>'
            '<a href="/courses/2/files/502">wrong course</a>'
            '<a hidden href="/files/123">hidden</a>'
            '<a href="/api/v1/courses/1/files/999/download">uncached</a>'
        )
        [link] = self.call(
            "get_resource_relations",
            course="1",
            kind="syllabus",
            resource_id="syllabus",
        )["rows"]
        self.assertTrue(link["unresolved"])
        self.assertEqual(link["resource_id"], "999")

    def test_navigate_scan_and_phrase(self):
        vision = self.root / "vision/files"
        vision.mkdir(parents=True)
        (vision / "501.json").write_text(
            json.dumps(
                {
                    "updated_at": demo.FILE_VERSION,
                    "pages": {"1": "Test [1].\nTest [1].", "3": "scan"},
                }
            )
        )
        [hit] = self.call("navigate_document", file_id=501, phrase="TEST [1].")["rows"]
        self.assertEqual(hit["matches"], 2)
        self.assertEqual(hit["source"], "transcription")
        self.assertIn(mcp.FENCE_OPEN, hit["excerpt"])
        [hit] = self.call("navigate_document", file_id=501, phrase="demo 101")["rows"]
        self.assertEqual(hit["source"], "extraction")
        self.assertEqual(
            self.call("navigate_document", file_id=501, first_page=3)["total"], 1
        )
        self.assertTrue(
            self.invoke("navigate_document", file_id=501, first_page=3, last_page=2)[
                "isError"
            ]
        )

    def test_pdf_native_bookmarks(self):
        pdf = mcp.canvas_pdf.load(ROOT / "vendor", "pypdf")
        writer = pdf.PdfWriter()
        for _ in range(3):
            writer.add_blank_page(width=120, height=100)
        parent = writer.add_outline_item(title="Chapter one", page_number=0)
        writer.add_outline_item(title="Examples", page_number=2, parent=parent)
        path = "files/book.pdf"
        writer.write(str(self.root / path))
        self.c["files"][0]["local_path"] = path
        result = self.call("navigate_document", file_id=501, view="outline")
        self.assertEqual(result["total_pages"], 3)
        self.assertEqual(
            [(r["depth"], r["page_number"]) for r in result["rows"]], [(0, 1), (1, 3)]
        )
        self.c["files"][0]["local_path"] = "snapshot.json"
        self.assertTrue(
            self.invoke("navigate_document", file_id=501, view="outline")["isError"]
        )

    def test_history_recovers_without_personal_data(self):
        a = self.c["assignment_groups"][0]["assignments"][0]
        failed = {"errors": {"assignments": "HTTP 503"}, "assignment_groups": []}
        sync.record_history(failed, self.c, NOW)
        self.assertNotIn("submission", json.dumps(failed["assignment_baseline"]))
        a.update(points_possible=15, description="<p>New instructions</p>")
        sync.record_history(self.c, failed, NOW)
        rows = self.call(
            "query_assignment_history", ids=[11], fields=["field", "before", "after"]
        )["rows"]
        self.assertEqual(
            {r["field"] for r in rows}, {"instructions", "points_possible"}
        )
        self.assertIn(mcp.FENCE_OPEN, rows[0]["after"]["excerpt"])
        self.assertEqual(rows[1]["before"], 10)
        self.assertEqual(rows[1]["after"], 15)
        old = json.loads(json.dumps(self.c))
        sync.record_history(self.c, old, NOW + dt.timedelta(days=121))
        self.assertEqual(self.call("query_assignment_history")["total"], 0)
