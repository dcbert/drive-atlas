#!/usr/bin/env python3
"""Copy dashboards into dashboards/, without data that belongs to one Grafana server."""

import argparse
import json
import sys
from pathlib import Path

import check

ROOT = Path(__file__).resolve().parent.parent
SERVER_KEYS = ("id", "version", "iteration", "gnetId", "meta", "snapshot", "__inputs", "__requires", "__elements")


def clean(dashboard):
    dashboard = dict(dashboard.get("dashboard", dashboard))
    for key in SERVER_KEYS:
        dashboard.pop(key, None)
    for variable in dashboard.get("templating", {}).get("list", []):
        if variable.get("type") in ("query", "datasource", "adhoc"):
            variable["current"] = {}
            variable["options"] = []
    for panel in check.panels(dashboard):
        panel.pop("snapshotData", None)
        panel.pop("libraryPanel", None)
    return dashboard


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="folder with drive-atlas-*.json")
    args = parser.parse_args()
    files = sorted(args.source.glob("drive-atlas-*.json"))
    if not files:
        sys.exit(f"No drive-atlas-*.json in {args.source}")

    results = {}
    for file in files:
        dashboard = clean(json.loads(file.read_text(encoding="utf-8")))
        if dashboard.get("uid") != file.stem:
            sys.exit(f"{file.name}: uid is {dashboard.get('uid')!r}, expected {file.stem!r}")
        results[f"{file.stem}.json"] = json.dumps(dashboard, ensure_ascii=False, indent=2) + "\n"

    words = check.private_words()
    problems = check.check_dashboards(results) + [
        f"{name}: {p}" for name, text in results.items() for p in check.check_text(text, words)
    ]
    if problems:
        print(*problems, sep="\n", file=sys.stderr)
        sys.exit("Nothing was written.")

    target = ROOT / "dashboards"
    target.mkdir(exist_ok=True)
    for old in target.glob("*.json"):
        if old.name not in results:
            old.unlink()
    for name, text in results.items():
        (target / name).write_text(text, encoding="utf-8")
    print(f"{len(results)} dashboards written to {target}")


if __name__ == "__main__":
    main()
