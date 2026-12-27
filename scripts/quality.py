#!/usr/bin/env python3
"""Select SOP-11 profiles and verify final-file inspection records."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
import zipfile

import plan_graph

PROFILES = Path(__file__).resolve().parents[1] / "docs" / "quality"
FORMATS = {
    "documents": "pdf docx",
    "presentations": "pptx",
    "spreadsheets": "xlsx",
    "multimedia": "mp4 mov webm m4v mp3 wav m4a",
}
HINTS = {
    **FORMATS,
    "frontend": "html htm css scss jsx tsx vue svelte",
    "backend": "sql",
    "infrastructure": "tf tfvars",
    "research": "md txt rst",
}
OFFICE = {
    "docx": ("word/document.xml", "document", "body"),
    "pptx": ("ppt/presentation.xml", "presentation", "sldId"),
    "xlsx": ("xl/workbook.xml", "workbook", "sheet"),
}
FIELDS = ("integrity", "visual", "accessibility", "privacy")
RECORDS = Path("logs/agent/quality")


def extension(path):
    return path.suffix.lower().lstrip(".")


def formatted(path):
    return any(extension(path) in types.split() for types in FORMATS.values())


def profiles(paths, extra):
    names = ["universal"]
    for path in paths:
        names.extend(name for name, types in HINTS.items() if extension(path) in types.split())
        if path.name.lower() == "dockerfile":
            names.append("infrastructure")
    for name in dict.fromkeys(names + extra):
        print((PROFILES / (name + ".md")).read_text(encoding="utf-8"))


def planned():
    if not Path("PLAN.md").exists():
        return []
    plan = plan_graph.parse(Path("PLAN.md").read_text(encoding="utf-8"))
    paths = []
    for n, contract in plan["contracts"].items():
        task = plan["tasks"].get(n)
        if task and not task["removed"] and task["state"] in (plan_graph.DOING, plan_graph.DONE):
            paths.append(Path(contract["out"]))
    return paths


def discover():
    # Without a scoped contract, protect standalone exports. Avoid treating
    # a code project's reference material as a delivery.
    outputs = planned()
    if outputs:
        return [p for p in outputs if formatted(p)]
    ignored = {"logs", "node_modules", "vendor", "__pycache__"}
    files = []
    for root, dirs, names in os.walk("."):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ignored]
        for name in names:
            path = Path(root) / name
            if formatted(path) and not name.startswith((".", "~$")):
                files.append(path)
    return sorted(files)


def inspect(path):
    # Preflight only. No rendering, macro execution or external resources.
    kind = extension(path)
    if not path.is_file() or not path.stat().st_size:
        raise ValueError("missing or empty artifact")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        if kind == "pdf":
            if stream.read(5) != b"%PDF-":
                raise ValueError("invalid PDF header")
            stream.seek(max(0, path.stat().st_size - 1024))
            if b"%%EOF" not in stream.read():
                raise ValueError("missing PDF end marker")
            stream.seek(0)
        elif kind in OFFICE:
            member, root, child = OFFICE[kind]
            with zipfile.ZipFile(stream) as archive:
                if archive.testzip() is not None:
                    raise ValueError("corrupt Office archive")
                for part in ("[Content_Types].xml", "_rels/.rels"):
                    with archive.open(part) as xml:
                        ET.parse(xml)
                with archive.open(member) as xml:
                    tree = ET.parse(xml)
                if tree.getroot().tag.split("}")[-1] != root or not any(
                    node.tag.split("}")[-1] == child for node in tree.iter()
                ):
                    raise ValueError("missing Office document content")
            stream.seek(0)
        for chunk in iter(lambda: stream.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def review(path, notes):
    digest = inspect(path)
    key = hashlib.sha256(os.fsencode(path.resolve())).hexdigest()
    record = RECORDS / (key + ".json")
    if notes is not None:
        RECORDS.mkdir(parents=True, exist_ok=True)
        record.write_text(json.dumps({"sha256": digest, "evidence": notes}, indent=2) + "\n",
                          encoding="utf-8")
    if not record.is_file():
        raise ValueError("inspection missing: open the final file and use quality --record")
    data = json.loads(record.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("sha256") != digest:
        raise ValueError("file changed: repeat inspection")
    evidence = data.get("evidence")
    if not isinstance(evidence, dict) or any(
        not isinstance(evidence.get(k), str) or not evidence[k].strip() for k in FIELDS
    ):
        raise ValueError("incomplete inspection record")
    print(f"  {path}: structural preflight and inspection record match ({record})")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--record", action="store_true", help="attest a successful inspection of one file")
    mode.add_argument("--verify", action="store_true", help="check files against recorded inspections")
    mode.add_argument("--auto", action="store_true", help="verify formatted outputs from the plan")
    mode.add_argument("--discover", action="store_true", help="also discover standalone exports")
    mode.add_argument("--checker", action="store_true", help="verify only formatted checker inputs")
    parser.add_argument("--profile", action="append", choices=sorted(HINTS), default=[])
    for field in FIELDS:
        parser.add_argument("--" + field, help="observed result for " + field)
    parser.add_argument("files", nargs="*", type=Path)
    args = parser.parse_args()
    paths = args.files
    notes = {k: getattr(args, k) for k in FIELDS}
    if args.profile and (args.record or args.verify or args.auto or args.discover or args.checker):
        parser.error("--profile selects guidance only. Run it before inspection.")
    if args.checker:
        paths = [p for p in paths if formatted(p)]
        if not paths:
            return 0
    elif args.record:
        if len(paths) != 1 or not all(v and v.strip() for v in notes.values()):
            parser.error("--record requires one file and --integrity --visual --accessibility --privacy")
    elif any(v is not None for v in notes.values()):
        parser.error("inspection notes require --record")
    elif args.auto or args.discover:
        paths = discover() if args.discover else [p for p in planned() if formatted(p)]
        if not paths:
            print("  No formatted outputs selected. Use verify quality FILE for explicit review.")
            return 0
    elif args.verify:
        if not paths:
            parser.error("specify at least one artifact")
    else:
        profiles(paths, args.profile)
        return 0
    failed = False
    for path in paths:
        try:
            review(path, notes if args.record else None)
        except (ValueError, KeyError, OSError, zipfile.BadZipFile, ET.ParseError, RuntimeError) as err:
            print(f"  {path}: {err}", file=sys.stderr)
            failed = True
    print("QUALITY: FAIL" if failed else "QUALITY: PASS")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
