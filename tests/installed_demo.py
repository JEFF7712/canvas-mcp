"""Smoke-test a wheel through its installed stdio command, outside app imports."""

import json
import subprocess
from importlib.metadata import version


def smoke():
    requests = [{"method": "initialize"}, {"method": "tools/list"}]
    for name, args in [
        ("query_assignments", {"ids": [15], "fields": ["id", "course_id"]}),
        (
            "get_resource_relations",
            {
                "course": "1",
                "kind": "assignment",
                "resource_id": "15",
                "relations": ["same_module"],
            },
        ),
        ("navigate_document", {"file_id": 502, "phrase": "rotation into torque"}),
        ("read_course_file", {"file_id": 502, "first_page": 1, "last_page": 1}),
        ("query_assignment_history", {"ids": [15], "where": {"field": ["due_at"]}}),
    ]:
        requests.append(
            {"method": "tools/call", "params": {"name": name, "arguments": args}}
        )
    requests.append(
        {
            "method": "tools/call",
            "params": {
                "name": "project_grade",
                "arguments": {
                    "course": "DEMO 101",
                    "group_scores": {"Homework": 95},
                    "assignment_scores": {"Midterm": 80},
                    "targets": {"B": 80},
                },
            },
        }
    )
    requests.append(
        {"method": "tools/call", "params": {"name": "canvas_status", "arguments": {}}}
    )
    messages = "".join(
        json.dumps({"jsonrpc": "2.0", "id": i, **req}) + "\n"
        for i, req in enumerate(requests)
    )
    proc = subprocess.run(
        ["canvas-mcp", "--demo"],
        input=messages,
        text=True,
        capture_output=True,
        check=True,
        timeout=30,
    )
    replies = [json.loads(line)["result"] for line in proc.stdout.splitlines()]
    assert replies[0]["serverInfo"]["version"] == version("canvas-mcp")
    names = {tool["name"] for tool in replies[1]["tools"]}
    assert len(names) == len(replies[1]["tools"])
    assert names == set(replies[-1]["structuredContent"]["server"]["tools"])
    assert {
        "get_inbox",
        "query_submissions",
        "get_resource_relations",
        "navigate_document",
    } <= names

    def rows(i):
        return replies[i]["structuredContent"]["result"]["rows"]

    assert rows(2) == [{"course_id": 1, "id": 15}]
    assert any(r["resource_id"] == "502" for r in rows(3))
    assert rows(4)[0]["page_number"] == 1
    assert "rotation into torque" in str(replies[5]["content"])
    assert rows(6)[0]["field"] == "due_at"
    scenario = replies[7]["structuredContent"]["result"]
    assert scenario["needed_average_on_remaining_percent"]["B"] == 62.9
    assert scenario["variables"] == ["Final exam"]
    print(f"Verified canvas-mcp {version('canvas-mcp')} with {len(names)} tools")


if __name__ == "__main__":
    smoke()
