#!/usr/bin/env python3
"""Fail if the repository contains private data, a broken dashboard or a protected name."""

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATASOURCES = {"${ds}", "-- Dashboard --", "-- Grafana --", "-- Mixed --"}
DATASOURCE_TYPES = {"grafana-postgresql-datasource", "datasource", "grafana"}
# Dashboards that come with the data logger.
STOCK_UIDS = {
    "jchmRiqUfXgTM", "WopVO_mgz", "TSmNYvRRk", "-pkIkhmRz", "jchmDbInfo", "_7WkNSyWk", "Y8upc6ZRk", "fu4SiQgWz",
    "ZzhF-aRWz", "NjtMTFggz", "kOuP_Fggz", "riqUfXgRz", "xo4BNRkZz", "1EZnXszMk", "SUBgwtigz", "FkUpJpQZk",
    "IiC07mgWz", "zhHx2Fggk", "RG_DxSmgk", "BHhxFeZRz", "zm7wN6Zgz", "lBIoQIggk",
}
SERVER_KEYS = {"id", "version", "iteration", "gnetId", "meta"}

PATTERNS = {
    "token or key": re.compile(
        r"glsa_\w+|glc_\w+|gh[pousr]_\w{20,}|github_pat_\w+|sk-[\w-]{20,}|AKIA[0-9A-Z]{16}|eyJ[\w-]{10,}\.[\w-]+"
        r"|-----BEGIN [A-Z ]*PRIVATE KEY|(?i:bearer\s+[\w.-]{16,})"),
    "hexadecimal secret": re.compile(r"\b[0-9a-f]{32,}\b"),
    "e-mail address": re.compile(r"\b[\w.+-]+@[\w-]+\.[a-z]{2,}\b", re.I),
    "IP address": re.compile(r"(?<![\d.])(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?![\d.])"),
    "private host": re.compile(r"\.ts\.net|umb" r"rel|\b[\w-]+\.(?:local|lan|internal|home\.arpa)\b|/home/\w+", re.I),
    "VIN": re.compile(r"\b(?=[A-HJ-NPR-Z0-9]*\d)(?=[A-HJ-NPR-Z0-9]*[A-HJ-NPR-Z])[A-HJ-NPR-Z0-9]{17}\b"),
    "session link": re.compile(r"claude\.ai", re.I),
}
DASHBOARD_PATTERNS = {
    "coordinates": re.compile(r"-?\d{1,2}\.\d{3,}\s*[,; ]\s*-?\d{1,3}\.\d{3,}"),
    "street address": re.compile(
        r"\b(?:Via|Viale|Piazza|Corso|Strada|Rue|Avenue|Calle)\s+(?:[a-z]+\s+)*[A-Z]\w+"
        r"|\b[A-Z]\w+(?:straße|strasse|weg|platz)\b|\b\d+\s+[A-Z]\w+\s+(?:Street|Road|Lane|Drive|Avenue)\b"),
}
PROTECTED = re.compile(r"tesla[\s_.-]*mate", re.I)
DISCLAIMER = (
    "This project is an unofficial community tool and is not affiliated with, endorsed by, "
    "or supported by the official Tesla" "Mate project.")
IMAGE_LINE = re.compile(r"^\s+image: tesla" r"mate/tesla" r"mate:\S+$", re.M)
LOCAL_IPS = {"127.0.0.1"}


def private_words():
    file = ROOT / "scripts" / "private-words.txt"
    if not file.exists():
        return []
    return [w.strip() for w in file.read_text(encoding="utf-8").splitlines() if w.strip()]


def panels(node):
    for panel in node.get("panels") or []:
        yield panel
        yield from panels(panel)


def walk(node, path=""):
    yield path, node
    if isinstance(node, dict):
        for key, value in node.items():
            yield from walk(value, f"{path}.{key}")
    elif isinstance(node, list):
        for i, value in enumerate(node):
            yield from walk(value, f"{path}[{i}]")


def check_text(text, words=()):
    found = []
    for label, pattern in PATTERNS.items():
        for match in pattern.finditer(text):
            if match.group() in LOCAL_IPS:
                continue
            found.append(f"{label}: {match.group()[:12]}...")
    lower = text.lower()
    found += [f"word from the private list, number {i}" for i, w in enumerate(words, 1) if w.lower() in lower]
    return found


def check_name(name, text):
    if name == "README.md":
        if text.count(DISCLAIMER) != 1:
            return ["the disclaimer must be there once, word for word"]
        text = text.replace(DISCLAIMER, "")
    if name == "demo/compose.yml":
        text = IMAGE_LINE.sub("", text, count=1)
    return ["protected name"] if PROTECTED.search(text) or PROTECTED.search(name) else []


def check_dashboards(files):
    problems, parsed, uids, titles = [], {}, {}, {}
    for name, text in files.items():
        try:
            parsed[name] = json.loads(text)
        except ValueError as error:
            problems.append(f"{name}: not valid JSON: {error}")
    for name, d in parsed.items():
        for key, seen in (("uid", uids), ("title", titles)):
            value = d.get(key)
            if not value:
                problems.append(f"{name}: no {key}")
            elif value in seen:
                problems.append(f"{name}: {key} {value!r} is also in {seen[value]}")
            seen[value] = name
    for name, d in parsed.items():
        def report(message, name=name):
            problems.append(f"{name}: {message}")

        for key in SERVER_KEYS & d.keys():
            report(f"server field {key!r}")
        variables = d.get("templating", {}).get("list", [])
        if not any(v.get("type") == "datasource" and v.get("name") == "ds" for v in variables):
            report("no datasource variable 'ds'")
        for v in variables:
            if v.get("type") in ("query", "datasource") and (v.get("current") or v.get("options")):
                report(f"variable {v.get('name')!r} has a saved value")
        ids = [p.get("id") for p in panels(d)]
        if len(ids) != len(set(ids)):
            report("two panels have the same id")
        for path, node in walk(d):
            if isinstance(node, dict):
                if "snapshotData" in node:
                    report(f"{path}: saved query result")
                source = node.get("datasource")
                if source is not None and not isinstance(source, dict):
                    report(f"{path}: datasource is not an object")
                elif source and (source.get("uid") not in DATASOURCES or source.get("type") not in DATASOURCE_TYPES):
                    report(f"{path}: datasource {source}")
                for key in ("lat", "lon", "latitude", "longitude"):
                    if isinstance(node.get(key), (int, float)) and node[key]:
                        report(f"{path}: fixed map position")
            elif isinstance(node, str):
                for uid in re.findall(r"/d(?:-solo)?/([\w-]+)", node):
                    if uid not in uids and uid not in STOCK_UIDS:
                        report(f"{path}: link to unknown dashboard {uid!r}")
                for url in re.findall(r"https?://[^\s\"')\]]+", node):
                    report(f"{path}: external address {url}")
                for label, pattern in DASHBOARD_PATTERNS.items():
                    if pattern.search(node):
                        report(f"{path}: {label}: {pattern.search(node).group()}")
    return problems


def png_metadata(data):
    position, found = 8, []
    while position + 8 <= len(data):
        size, kind = int.from_bytes(data[position:position + 4], "big"), data[position + 4:position + 8]
        if kind in (b"tEXt", b"zTXt", b"iTXt", b"eXIf"):
            found.append(kind.decode())
        position += size + 12
    return found


def main():
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=ROOT, check=True, capture_output=True, text=True).stdout
    names = [n for n in listed.split("\0") if n and (ROOT / n).is_file()]
    problems, dashboards, words = [], {}, private_words()
    for name in names:
        data = (ROOT / name).read_bytes()
        if name.endswith(".png"):
            problems += [f"{name}: metadata {kind}" for kind in png_metadata(data)]
            continue
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            problems.append(f"{name}: unexpected binary file")
            continue
        pinned = re.sub(r"(uses: [\w./-]+@)[0-9a-f]{40}\b", r"\1", text)
        problems += [f"{name}: {p}" for p in check_text(pinned, words) + check_name(name, text)]
        if name.startswith("dashboards/"):
            dashboards[name] = text
    if "README.md" not in names:
        problems.append("README.md is missing")
    if not dashboards:
        problems.append("no dashboards found")
    problems += check_dashboards(dashboards)
    if problems:
        print(*problems, sep="\n")
        sys.exit(f"{len(problems)} problem(s) found")
    print(f"OK: {len(names)} files, {len(dashboards)} dashboards")


if __name__ == "__main__":
    main()
