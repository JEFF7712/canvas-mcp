"""Compare canvas_status.server.tools and an independent client inventory."""

import argparse
import json
from pathlib import Path


def inventory(path: Path) -> set[str]:
    items = json.loads(path.read_text())
    if (
        not isinstance(items, list)
        or not items
        or not all(isinstance(s, str) and s for s in items)
    ):
        raise ValueError(f"{path} must contain a nonempty JSON array of tool names")
    if len(set(items)) != len(items):
        raise ValueError(f"{path} contains duplicate tool names")
    return set(items)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("advertised", type=Path)
    parser.add_argument("visible", type=Path)
    args = parser.parse_args()
    try:
        advertised, visible = inventory(args.advertised), inventory(args.visible)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    print(
        json.dumps(
            {
                "advertised": len(advertised),
                "visible": len(visible),
                "missing_from_client": sorted(advertised - visible),
                "unknown_to_server": sorted(visible - advertised),
            },
            indent=2,
        )
    )
    return int(advertised != visible)


if __name__ == "__main__":
    raise SystemExit(main())
