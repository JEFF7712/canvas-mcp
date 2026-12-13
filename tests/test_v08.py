"""Sanitized regressions for academic questions from the 0.8 evaluation."""

import datetime as dt
import importlib
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
mcp = importlib.import_module("canvas_mcp")
demo = importlib.import_module("canvas_demo")
policy = importlib.import_module("canvas_policy")
data = mcp.data
NOW = dt.datetime(2026, 12, 8, 12, tzinfo=dt.UTC)
SCALE = """Grade cutoffs may be lowered.
[100,90) A [90,87) AB [87,77) B [77,74) BC [74,62) C [62,50) D [50,0] F"""
FINAL = {
    "url": "final-exam-information",
    "title": "Final Exam Information",
    "body": "<p>The final exam is on December 12, 2026, Room: Hall 1125.</p>",
}


def group(name, items):
    return {"name": name, "assignments": items}


class AcademicQuestions(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.server = mcp.Server(
            demo.prepare(Path(temp.name), NOW), clock=lambda: NOW, deps=ROOT / "vendor"
        )
        self.snap = self.server.snapshot()
        self.c = self.snap["courses"][0]
        self.c.update(
            files=[],
            pages=[],
            assignment_groups=[],
            calendar=[],
            syllabus_html="",
            apply_group_weights=False,
        )
        self.server.snapshot = lambda: self.snap
        self.text = {}
        self.server.file_text = lambda f: self.text.get(f["id"], [])

    def add(self, i, name, *pages):
        self.c["files"].append(
            {
                "id": i,
                "display_name": name,
                "content_type": "application/pdf",
                "local_path": str(i),
            }
        )
        self.text[i] = pages

    def invoke(self, name, meta=None, **args):
        reply = mcp.handle(
            self.server,
            {
                "method": "tools/call",
                "id": 1,
                "jsonrpc": "2.0",
                "params": {
                    "name": name,
                    "arguments": {"course": "DEMO 101", **args},
                    "_meta": meta or {},
                },
            },
        )["result"]
        self.assertFalse(reply.get("isError"), str(reply)[:300])
        return reply

    def call(self, name, **args):
        return self.invoke(name, **args)["structuredContent"]["result"]

    def test_manifest_both_directions(self):
        self.assertEqual(
            mcp.compare_manifest({"a", "b"}, {"b", "c"}),
            {
                "matches": False,
                "missing_from_client": ["a"],
                "unknown_to_server": ["c"],
            },
        )

    def test_survey_and_platform(self):
        survey = demo._assignment(
            1, "Survey", 1, None, 0.5, "graded", ["external_tool"]
        )
        hw = demo._assignment(2, "HW11", 1, None, types=["external_tool"])
        self.add(3, "Syllabus.pdf", "Homework must be submitted through Gradescope.")
        self.c["grading_policy"] = policy.extract(
            self.snap, self.c, self.server.file_text
        )
        status = data.work_status(survey, NOW, self.c)
        self.assertTrue(status["assignment_requires_student_work"])
        self.assertFalse(status["action_needed_now"])
        self.assertIsNone(status["action_reason"])
        self.assertEqual(status["submission_platform"], "external tool")
        status = data.work_status(hw, NOW, self.c)
        self.assertEqual(status["submission_platform"], "gradescope")
        self.assertEqual(status["platform_source"]["file_id"], 3)
        self.assertIsNone(status["action_needed_now"])

    def test_calendar_and_unresolved_final(self):
        self.c["pages"] = [FINAL]
        self.c["assignment_groups"] = [
            group("Writing", [demo._assignment(1, "Final essay", 10, None)])
        ]
        [event] = self.call("get_calendar")
        self.assertIn("1125", event["location"])
        self.assertIn("final-exam-information", event["primary_source"]["url"])
        p = self.call("project_grade", targets={"A": 90})
        self.assertFalse(p["projection_complete"])
        self.assertTrue(p["requires_future_work"])
        self.assertEqual(p["unresolved_future_work"][0]["date"], "2026-12-12")

    def test_final_only(self):
        self.add(
            3,
            "Syllabus.pdf",
            "intro",
            SCALE + "\nHomework: 10%\nMidterm 1: 25%\nMidterm 2: 25%\nFinal exam: 40%",
        )
        self.c["assignment_groups"] = [
            group(
                name,
                [
                    demo._assignment(
                        i, name, 60, None, score, "graded" if i < 4 else "unsubmitted"
                    )
                ],
            )
            for i, (name, score) in enumerate(
                [
                    ("Homework", None),
                    ("Midterm 1", None),
                    ("Midterm 2", 40),
                    ("Final exam", None),
                ],
                1,
            )
        ]
        self.c["pages"] = [FINAL]
        p = self.call(
            "project_grade", group_scores={"Homework": 95}, assignment_scores={"2": 80}
        )
        self.assertEqual(
            p["policy"]["targets"],
            {"A": 90, "AB": 87, "B": 77, "BC": 74, "C": 62, "D": 50},
        )
        self.assertEqual(p["policy"]["target_source"]["page_number"], 2)
        self.assertEqual(p["variables"], ["Final exam"])
        self.assertEqual(p["needed_average_on_remaining_percent"]["B"], 77.1)
        self.assertIsNone(p["needed_average_on_remaining_percent"]["A"])
        self.assertFalse(p["unresolved_future_work"])
        with self.assertRaises(data.CanvasLookupError):
            data.project_grade(
                self.c, group_scores={"Homework": 80}, assignment_scores={"1": 90}
            )

    def test_inferred_exam_and_drops(self):
        self.add(
            3,
            "Syllabus.pdf",
            "Problem Sets (Best 10 of 11): 25%\nExam #1: 25%\nExam #2: 25%\nExam #3: 25%",
        )
        self.c["assignment_groups"] = [
            group(
                "Exams",
                [
                    demo._assignment(i, f"Exam #{i}", 100, None, 85, "graded")
                    for i in (1, 2)
                ],
            ),
            group(
                "Assignments",
                [
                    demo._assignment(i, f"Set {i}", 10, None, 9, "graded")
                    for i in range(10, 21)
                ],
            ),
        ]
        p = self.call("project_grade", targets={"B": 80})
        self.assertEqual(p["groups"][0]["weight"], 75)
        self.assertEqual(p["groups"][1]["drop_lowest"], 1)
        self.assertEqual(
            p["inferred_future_work"],
            [{"name": "Exam #3", "points": 100, "group": "Exams"}],
        )
        self.assertFalse(p["projection_complete"])
        self.c["assignment_groups"][0]["assignments"][0]["points_possible"] = 75
        self.assertNotIn(
            "components", policy.extract(self.snap, self.c, self.server.file_text)
        )

    def test_stale_and_conflicting_syllabi(self):
        self.add(1, "Syllabus.pdf", SCALE)
        self.add(2, "Syllabus revision.pdf", SCALE.replace("90", "91"))
        self.assertEqual(
            policy.extract(self.snap, self.c, self.server.file_text),
            {"conflicts": ["targets"]},
        )
        self.c["files"][0]["cache_stale"] = True
        self.assertEqual(
            policy.extract(self.snap, self.c, self.server.file_text)["targets"][
                "value"
            ]["A"],
            91,
        )

    def test_paraphrase_and_coverage(self):
        self.add(1, "Lecture 5.pdf", "Central limit theorem and sample means")
        self.c["inaccessible_files"] = [9]
        r = self.invoke(
            "search_course_materials",
            mode="semantic",
            query="why does an average of many independent observations become bell shaped",
        )["structuredContent"]
        self.assertEqual(r["result"][0]["file_id"], 1)
        self.assertFalse(
            r["search_diagnostics"]["coverage"][0]["file_discovery_complete"]
        )

    def test_screen_page_not_entire_paper(self):
        self.c["pages"] = [
            {
                **FINAL,
                "body": FINAL["body"]
                + "<p>Conditional distributions will not be relevant.</p>",
            }
        ]
        self.add(
            1,
            "Final Exam F23.pdf",
            "Convolution. Find the conditional density.",
            "Convolution. Compute the sum of independent variables.",
        )
        guide = self.call(
            "get_course_overview", detail="exam_prep", topics=["convolution"]
        )
        self.assertEqual(
            [h["page_number"] for h in guide["topics"][0]["practice"]], [2]
        )

    def test_instruction_over_bibliography(self):
        self.add(
            1,
            "Reading.pdf",
            "References\nFunctionalism, artificial intelligence 1991 1995 1996 2001",
        )
        self.add(
            2,
            "Handout 9.pdf",
            "Functionalism and artificial intelligence in cognitive science",
        )
        hits = self.call(
            "search_course_materials", query="functionalism artificial intelligence"
        )
        self.assertEqual([h["file_id"] for h in hits], [2, 1])

    def test_variants_and_section_number(self):
        self.assertEqual(
            data.lecture_key("ABC_L38_Completed.pdf"), data.lecture_key("ABC_L38.pdf")
        )
        self.assertTrue(
            math.isinf(data.lecture_number("Notes - Nov 10 and 12 - Lec 001.pdf"))
        )

    def test_pair_evidence(self):
        self.add(1, "Final Exam F23.pdf")
        self.add(2, "Final Exam F23 Sol.pdf")
        self.c["pages"] = [
            {
                **FINAL,
                "body": "".join(
                    f'<a href="/courses/{self.c["id"]}/files/{i}">File</a>'
                    for i in (1, 2)
                ),
            }
        ]
        [r] = self.call(
            "get_resource_relations",
            kind="file",
            resource_id="2",
            relations=["solution_to"],
        )["rows"]
        self.assertEqual(r["resource_id"], "1")
        self.assertEqual(r["evidence"]["page"], FINAL["url"])

    def test_criteria(self):
        labels = ["Structure", "Originality", "Clarity", "Validity", "Philosophy"]
        html = (
            "<table><tr><th>Criterion</th><th>Details</th></tr>"
            + "".join(f"<tr><td>{k}</td><td>Discuss</td></tr>" for k in labels)
            + "</table>"
        )
        self.assertEqual([r["criterion"] for r in data.embedded_criteria(html)], labels)

    def test_structured_only(self):
        both = self.invoke("get_course_overview", detail="full")
        single = self.invoke(
            "get_course_overview", {"canvas/structuredOnly": True}, detail="full"
        )
        self.assertEqual(single["structuredContent"], both["structuredContent"])
        self.assertLess(len(json.dumps(single)), 0.6 * len(json.dumps(both)))

    def test_calendar_merges_room_from_instructor_page(self):
        self.c["pages"] = [FINAL]
        self.c["calendar"] = [
            {"id": 55, "title": "Final Exam", "start_at": "2026-12-12T17:00:00Z"}
        ]
        [row] = self.call("get_calendar")
        self.assertIn("1125", row["location"])
        self.assertEqual(row["corroborating_source_count"], 1)
        self.assertTrue(row["url"])

    def test_block_navigation_and_stale_anchor(self):
        resources = importlib.import_module("canvas_resources")
        self.add(3, "Lecture 3.pdf", "Proof by induction.\n\nExample 1.\n\nx = 4")

        def navigate(**args):
            return resources.navigate(
                self.snap,
                {"file_id": 3, "view": "blocks", **args},
                self.server.file_text,
                lambda _: None,
            )["rows"]

        proof, example, equation = navigate()
        self.assertEqual(proof["next_block"], example["block_id"])
        self.assertEqual(
            navigate(after_block=proof["block_id"], block_kind="example"), [example]
        )
        self.assertTrue(equation["verify_with_image"])
        self.text[3] = ["Changed"]
        with self.assertRaises(data.CanvasLookupError):
            navigate(after_block=proof["block_id"])

    def test_questions_span_pages_and_parts(self):
        resources = importlib.import_module("canvas_resources")
        self.add(
            4,
            "Final Exam S24.pdf",
            "Name: ________ Show all work on every problem.",
            "1. (8 points) Compute P(A).",
            "2. (12 points) Let X and Y be independent.\n"
            "(a) Derive the density of X + Y.\n(b) Show that it is symmetric.",
            "(c) Now let X and Y be Exp(1). Find the density of X + Y.",
            "3. Let U and V be uniform. Find the density of U + V.",
            "(This page was intentionally left blank.) Page 6",
        )

        def navigate(**args):
            return resources.navigate(
                self.snap, {"file_id": 4, **args}, self.server.file_text, lambda _: None
            )

        found = navigate(view="questions")
        self.assertEqual(found["question_count"], 3)
        self.assertEqual(found["rows"][2]["pages"], [5])
        second = found["rows"][1]
        self.assertEqual(second["question_id"], "4:q2")
        self.assertEqual(second["pages"], [3, 4])
        self.assertEqual(
            [(p["label"], p["page_number"]) for p in second["subquestions"]],
            [("a", 3), ("b", 3), ("c", 4)],
        )
        blocks = navigate(view="blocks", first_page=4, last_page=4)["rows"]
        self.assertEqual({b["question_id"] for b in blocks}, {"4:q2"})
        self.assertNotIn("question_id", navigate(view="blocks", last_page=1)["rows"][0])
        self.c["pages"] = [FINAL]
        guide = self.call("get_course_overview", detail="exam_prep", topics=["density"])
        practice = guide["topics"][0]["practice"]
        self.assertEqual(
            sorted((h["question_id"], tuple(h["question_pages"])) for h in practice),
            [("4:q2", (3, 4)), ("4:q3", (5,))],
        )

    def test_typed_pdf_sections_become_blocks(self):
        resources = importlib.import_module("canvas_resources")
        rows = resources._blocks(
            1,
            3,
            "extraction",
            "Course Description\nThis course covers probability including random\n"
            "variables and limit theorems.\nGRADING POLICY\nHomework 20%, exams 80%.\n"
            "3. Late Work\nNo late homework.\n4. Find P(A)",
        )
        self.assertEqual(
            [(r["kind"], r["text"][:14]) for r in rows],
            [
                ("heading", "Course Descrip"),
                ("paragraph", "This course co"),
                ("heading", "GRADING POLICY"),
                ("paragraph", "Homework 20%, "),
                ("heading", "3. Late Work"),
                ("paragraph", "No late homewo"),
                ("problem", "4. Find P(A)"),
            ],
        )

    def test_derivations_group_equations_across_pages(self):
        resources = importlib.import_module("canvas_resources")
        self.add(
            5,
            "Lecture 20.pdf",
            "$$ \\text{Binomial CLT} $$\n$$ M_n(t) = E[e^{tZ_n}] $$\n"
            "Since the X_i are independent\n$$ M_n(t) = (M(t/\\sqrt{n}))^n $$",
            "$$ \\rightarrow e^{t^2/2} $$\n$$ \\text{Topics} $$",
        )

        def navigate(**args):
            return resources.navigate(
                self.snap,
                {"file_id": 5, "view": "blocks", **args},
                self.server.file_text,
                lambda _: None,
            )["rows"]

        [derivation] = navigate(block_kind="derivation")
        self.assertEqual(derivation["pages"], [1, 2])
        self.assertEqual(len(derivation["children"]), 4)
        rows = navigate()
        self.assertEqual(
            [r.get("parent") == derivation["block_id"] for r in rows],
            [False, True, True, True, True, False],
        )
        self.assertEqual(derivation["next_block"], rows[-1]["block_id"])
        self.assertEqual(navigate(after_block=derivation["block_id"]), [rows[-1]])

    def test_percentage_cutoffs(self):
        expected = {"A": 93, "AB": 88, "B": 80, "BC": 75, "C": 68, "D": 60}
        bounds = ["100", "92.99", "87.99", "79.99", "74.99", "67.99"]
        for sep in ["-", "–", "—", "−"]:
            table = "\n".join(
                f"{key}   {lo}% {sep} {hi}%"
                for (key, lo), hi in zip(expected.items(), bounds, strict=True)
            )
            self.assertEqual(policy._cutoffs(table), expected)
            self.assertFalse(policy._cutoffs(table.replace("79.99", "78.99")))
            self.assertFalse(policy._cutoffs(table.split("\nD")[0]))
        for symbol in ["≥", ">="]:
            self.c["syllabus_html"] = (
                "<table>"
                + "".join(
                    f"<tr><th>{key}</th><td>{symbol} {lo}%</td></tr>"
                    for key, lo in expected.items()
                )
                + "</table>"
            )
            r = policy.extract(self.snap, self.c, self.server.file_text)
            self.assertEqual(r["targets"]["value"], expected)
        self.c["syllabus_html"] = ""
        self.c["pages"] = [
            {
                "url": "policies-and-grading",
                "title": "Policies And Grading",
                "body": "<h2>Grade Thresholds</h2><p>A >= 93%</p><p>AB >= 88%</p>"
                "<p>B >= 80%</p><p>BC >= 75%</p><p>C >= 70%</p><p>D >= 60%</p>"
                "<p>This audit may lead us to lower some of these thresholds.</p>",
            }
        ]
        r = policy.extract(self.snap, self.c, self.server.file_text)
        self.assertEqual(r["targets"]["value"]["C"], 70)
        self.assertEqual(r["targets"]["source"]["page"], "policies-and-grading")
        self.assertTrue(r["targets"]["may_lower"])
        self.c["pages"] = []
        self.c["grading_policy"] = {"conflicts": []}
        self.add(9, "Syllabus.pdf", "", "", table)
        r = self.call("project_grade")
        self.assertEqual(r["policy"]["targets"], expected)
        self.assertEqual(r["policy"]["target_source"]["page_number"], 3)
        self.assertEqual(
            self.call("project_grade", targets={"A": 95})["policy"]["target_source"],
            "caller",
        )

    def test_partial_results_are_diagnostic(self):
        self.c["assignment_groups"] = [
            group(
                "Work",
                [
                    demo._assignment(1, "Paper", 100, None, 90, "graded"),
                    demo._assignment(2, "Report", 100, None),
                ],
            )
        ]
        targets = {"A": 99, "B": 80, "D": 40}
        r = self.call("project_grade", targets=targets)
        self.assertEqual(
            [t["status"] for t in r["target_results"]],
            ["unreachable_under_assumptions", "attainable", "secured"],
        )
        self.c["pages"] = [FINAL]
        r = self.call("project_grade", targets=targets)
        self.assertIsNone(r["needed_average_on_remaining_percent"])
        self.assertIsNone(r["needed_average_on_unscored_percent"])
        self.assertEqual(
            r["diagnostics"]["partial_model"]["needed_average_on_remaining_percent"][
                "B"
            ],
            70,
        )
        self.assertTrue(
            all(
                t["status"] == "insufficient_data" and t["required_score"] is None
                for t in r["target_results"]
            )
        )

    def test_secured_targets_hold_in_conditional_models(self):
        self.c["assignment_groups"] = [
            group(
                "Work",
                [
                    demo._assignment(1, "Paper", 100, None, 100, "graded"),
                    demo._assignment(2, "Report", 40, None),
                ],
            )
        ]
        r = self.call("project_grade")
        self.assertFalse(r["projection_complete"])
        statuses = [t["status"] for t in r["target_results"]]
        self.assertEqual(statuses[0], "attainable")
        self.assertEqual(statuses[-1], "secured")

    def test_exam_identity_survives_an_earlier_event(self):
        self.c["pages"] = [FINAL]
        [event] = self.call("get_calendar")
        event_id = event["event_id"]
        self.assertEqual(self.call("get_briefing", days=7)["agenda"][0]["id"], event_id)
        self.c["calendar"] = [
            {"id": 33, "title": "Midterm", "start_at": "2026-12-09T12:00:00Z"}
        ]
        result = self.server.call(
            "query_events",
            {"courses": ["DEMO 101"], "ids": [33, event_id], "sort_by": "id"},
        )[0]["_structured"]["result"]
        self.assertEqual([e["id"] for e in result["rows"]], [33, event_id])
        self.assertEqual(result["rows"][0]["event_id"], f"{self.c['id']}:calendar:33")
        self.assertEqual(
            self.call("get_exam_schedule")["exams"][-1]["event_id"], event_id
        )

    def test_display_blocks(self):
        resources = importlib.import_module("canvas_resources")
        rows = resources._blocks(
            1,
            1,
            "transcription",
            r"""$$ \text{Limit theorem} $$
$$ M_X(t) $$
$$ \rightarrow e^{t^2/2} $$
\[ \prod M_i(t) \]
Derivation of the result""",
        )
        self.assertEqual(
            [x["kind"] for x in rows],
            ["heading", "equation", "equation", "equation", "derivation"],
        )
        self.assertTrue(all(x["verify_with_image"] for x in rows))

    def test_questions_on_same_page(self):
        self.c["pages"] = [
            {
                **FINAL,
                "body": FINAL["body"]
                + "<p>Conditional distributions will not be relevant.</p>",
            }
        ]
        self.add(
            5,
            "Final Exam F23.pdf",
            "Question 1. Use convolution to find a conditional density.\nQuestion 2. Use convolution to find the sum of independent variables.\nQuestion 3. Find the minimum.",
        )
        guide = self.call(
            "get_course_overview", detail="exam_prep", topics=["convolution"]
        )
        [hit] = guide["topics"][0]["practice"]
        self.assertEqual(hit["question_number"], "2")
        self.assertNotIn("conditional", hit["excerpt"])
        self.assertNotIn("minimum", hit["excerpt"])

    def test_intent_prefers_instruction_and_hides_solutions(self):
        self.add(1, "Final exam solutions.pdf", "Covariance definition.")
        self.add(2, "Lecture 3.pdf", "Understanding covariance.")
        self.c["assignment_groups"] = [
            group("Homework", [demo._assignment(12, "HW", 10, None)])
        ]

        def first(intent, **extra):
            return self.call(
                "get_assignment_materials",
                assignment="12",
                intent=intent,
                focus="covariance",
                **extra,
            )["materials"]

        self.assertEqual([x["file_id"] for x in first("learn")], [2])
        self.assertEqual(first("verify")[0]["file_id"], 1)
        self.assertEqual(first("verify", exclude_types=["solution"])[0]["file_id"], 2)
        self.assertEqual(first("complete", prefer_types=["lecture"])[0]["file_id"], 2)

    def test_practice_needs_the_named_statistic(self):
        self.add(
            1,
            "Final exam F24.pdf",
            "4. Find constants a and b so that aX + b has mean zero and variance one.",
        )
        self.add(
            2,
            "Final exam S23.pdf",
            "3. Let X1, ..., Xn be iid with mean mu and variance sigma^2. "
            "Find the mean and variance of the sample mean.",
        )
        self.c["assignment_groups"] = [
            group("Homework", [demo._assignment(12, "HW11", 10, None)])
        ]
        rows = self.call(
            "get_assignment_materials",
            assignment="12",
            intent="practice",
            focus="sample mean and sample variance",
        )["materials"]
        self.assertEqual([x["file_id"] for x in rows], [2])
        self.assertIn("shows sample mean", rows[0]["reasons"])
        self.assertTrue(data.shows_math_object("sample variance", "E[S^2] = sigma^2"))
        self.assertFalse(data.shows_math_object("sample variance", "Var(X) = 1"))

    def test_coverage_gaps(self):
        self.c["videos"] = [
            {"captions_error": "LTI metadata unavailable (HTTP 403)"},
            {"captions_error": "no captions published"},
        ]
        r = self.server.course_coverage(self.c)
        self.assertEqual(
            r["caption_gaps"], {"metadata_access_denied": 1, "unpublished": 1}
        )
        self.assertEqual(r["coverage_state"], "partial")

    def test_only_the_first_fence_explains_itself(self):
        out = mcp.fence({"rows": [{"excerpt": "one"}, {"excerpt": "two"}]})
        first, second = (r["excerpt"] for r in out["rows"])
        self.assertTrue(first.startswith(mcp.FENCE_OPEN))
        self.assertEqual(second, f"{mcp.FENCE_SHORT}\ntwo\n{mcp.FENCE_CLOSE}")

    def test_server_content_mode(self):
        self.server.structured_only = True
        single = self.invoke("get_course_overview")
        self.assertIn("structuredContent", single["content"][0]["text"])
        both = self.invoke("get_course_overview", {"canvas/structuredOnly": False})
        self.assertEqual(
            json.loads(both["content"][0]["text"]), single["structuredContent"]
        )

    def test_convolution_by_method_without_the_term(self):
        self.c["pages"] = [FINAL]
        self.add(
            8,
            "Final Exam F23.pdf",
            "5. Let X and Y be independent. Find the probability density function of X + Y.",
            "6. Let X and Y be independent. Find the distribution of their minimum.",
        )
        r = self.call("get_course_overview", detail="exam_prep", topics=["convolution"])
        [hit] = r["topics"][0]["practice"]
        self.assertEqual((hit["page_number"], hit["question_number"]), (1, "5"))

    def test_id_queries_report_relevant_errors(self):
        self.c["errors"] = {"calendar": "HTTP 403", "assignments": "HTTP 503"}
        r = self.server.call("query_assignments", {"ids": [800]})[0]["_structured"][
            "result"
        ]
        self.assertEqual(r["errors"][str(self.c["id"])], {"assignments": "HTTP 503"})

    def test_exact_event_lookups_skip_unrelated_course_errors(self):
        self.c["pages"] = [FINAL]
        other = self.snap["courses"][1]
        other["errors"] = {"calendar": "HTTP 403"}
        self.c["errors"] = {"pages": "HTTP 404"}
        [event] = self.call("get_calendar")

        def lookup(ids):
            reply = self.server.call("query_events", {"ids": ids})
            return reply[0]["_structured"]["result"]

        r = lookup([event["event_id"]])
        self.assertEqual(len(r["rows"]), 1)
        self.assertEqual(r["errors"], {str(self.c["id"]): {"pages": "HTTP 404"}})
        r = lookup([f"{other['id']}:exam:2026-12-20"])
        self.assertEqual(r["errors"], {str(other["id"]): {"calendar": "HTTP 403"}})
        r = lookup([999])
        self.assertEqual(len(r["errors"]), 2)

    def test_bibliography_without_heading(self):
        self.assertTrue(
            data.bibliography("A, X. (1999). Essay. B, Y. (2004). Another paper.")
        )
        self.assertFalse(
            data.bibliography("Building on the findings of Jones (2002), we show ...")
        )
