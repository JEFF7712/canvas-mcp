"""Score saved Canvas search runs against a private JSON answer key."""

from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path
from typing import Any

K = 5


def matches(hit: dict[str, Any], reference: dict[str, Any]) -> bool:
    """Match the pinned citation exactly, including deduplicated copies."""
    return any(
        all(candidate.get(key) == value for key, value in reference.items())
        for candidate in (hit, *hit.get("also_in", []))
    )


def score_run(cases: list[dict[str, Any]], run: dict[str, Any]) -> dict[str, Any]:
    entries = {row["id"]: row for row in run["results"]}
    rows = []
    for case in cases:
        references = case["expected"]
        if not references or any(
            not reference
            or not (
                {"file_id", "page_number"} <= reference.keys()
                or {"video_id", "start"} <= reference.keys()
                or "page" in reference
            )
            for reference in references
        ):
            raise ValueError(f"{case['id']} needs at least one page or video citation")
        entry = entries[case["id"]]
        for key in ("query", "course", "mode"):
            if entry[key] != case[key]:
                raise ValueError(
                    f"{case['id']} has a different {key} in the captured run"
                )
        ranks = [
            next(
                (
                    rank
                    for rank, hit in enumerate(entry["hits"][:K], 1)
                    if matches(hit, reference)
                ),
                None,
            )
            for reference in references
        ]
        first = min((rank for rank in ranks if rank is not None), default=None)
        rows.append(
            {
                "id": case["id"],
                "recall_at_5": sum(rank is not None for rank in ranks)
                / len(references),
                "first_hit_rank": first,
                "latency_ms": entry["ms"],
            }
        )
    if not rows:
        raise ValueError("The answer key has no cases")
    return {
        "server_version": run["server_version"],
        "synced_at": run["synced_at"],
        "recall_at_5": round(statistics.mean(row["recall_at_5"] for row in rows), 3),
        "mrr_at_5": round(
            statistics.mean(
                1 / row["first_hit_rank"] if row["first_hit_rank"] else 0.0
                for row in rows
            ),
            3,
        ),
        "median_latency_ms": round(
            statistics.median(row["latency_ms"] for row in rows), 1
        ),
        "cases": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("answer_key", type=Path)
    parser.add_argument("runs", type=Path, nargs="+")
    args = parser.parse_args()
    answer_key = json.loads(args.answer_key.read_text())
    print(
        json.dumps(
            [score_run(answer_key, json.loads(path.read_text())) for path in args.runs],
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
