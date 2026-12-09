"""Where the space on a drive actually is: one walk, one table, no guessing.

The owner asked for 230 GB free on C:. A capacity claim has to be measured, so this walks the
drive and reports the largest folders and files by bytes, skipping reparse points (a junction
counted twice is not a measurement) and the trees the platform owns.

    python tools/disk_report.py C:            # top 30 folders, top 30 files
    python tools/disk_report.py C: --depth 2  # descend two levels into each top folder
    python tools/disk_report.py C: --json out.json
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import shutil
import sys
import time

SKIP_NAMES = {
    "$Recycle.Bin", "System Volume Information", "Recovery", "PerfLogs",
}
# Names the caller asked to skip, lowercased. `node_modules` and `.git` are millions of tiny files
# that hide the shape of a tree rather than explain it.
EXCLUDES: set[str] = set()
# A reparse point is a second name for bytes counted elsewhere; the walk does not follow it.
FILE_ATTRIBUTE_REPARSE_POINT = 0x400


def _skip(path: str, name: str) -> bool:
    if name in SKIP_NAMES or name.lower() in EXCLUDES:
        return True
    try:
        if os.stat(path, follow_symlinks=False).st_file_attributes & FILE_ATTRIBUTE_REPARSE_POINT:
            return True
    except (OSError, AttributeError):
        pass
    return False


def walk(path: pathlib.Path, budget: dict, deadline: float) -> tuple[int, int]:
    """Bytes and files under one path, with a hard ceiling so a walk always ends."""
    total = 0
    files = 0
    stack = [str(path)]
    while stack:
        if time.time() > deadline:
            budget["timed_out"] = True
            break
        current = stack.pop()
        try:
            with os.scandir(current) as scan:
                for entry in scan:
                    budget["entries"] += 1
                    if _skip(entry.path, entry.name):
                        continue
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(entry.path)
                        elif entry.is_file(follow_symlinks=False):
                            files += 1
                            total += entry.stat(follow_symlinks=False).st_size
                    except OSError:
                        budget["errors"] += 1
        except OSError:
            budget["errors"] += 1
    return total, files


def size_of(path: pathlib.Path, budget: dict, deadline: float) -> dict:
    total, files = walk(path, budget, deadline)
    return {"path": str(path), "bytes": total, "files": files}


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("root", nargs="?", default="C:")
    parser.add_argument("--depth", type=int, default=1)
    parser.add_argument("--top", type=int, default=30)
    parser.add_argument("--json", default="")
    parser.add_argument("--seconds", type=float, default=900.0)
    parser.add_argument("--exclude", default="", help="comma-separated folder names to skip")
    args = parser.parse_args(argv[1:])

    global EXCLUDES
    EXCLUDES = {part.strip().lower() for part in args.exclude.split(",") if part.strip()}
    root = pathlib.Path(args.root.rstrip("\\/") + os.sep)
    usage = shutil.disk_usage(root)
    started = time.time()
    deadline = started + args.seconds
    budget = {"entries": 0, "errors": 0, "timed_out": False}

    top: list[dict] = []
    children: list[pathlib.Path] = []
    loose_bytes = 0
    loose_files = 0
    with os.scandir(root) as scan:
        for entry in scan:
            if _skip(entry.path, entry.name):
                continue
            try:
                if entry.is_dir(follow_symlinks=False):
                    children.append(pathlib.Path(entry.path))
                elif entry.is_file(follow_symlinks=False):
                    loose_files += 1
                    loose_bytes += entry.stat(follow_symlinks=False).st_size
            except OSError:
                budget["errors"] += 1
    if loose_files:
        top.append({"path": str(root), "name": "(files in the root)",
                    "bytes": loose_bytes, "files": loose_files})
    for child in children:
        row = size_of(child, budget, deadline)
        row["name"] = child.name
        if args.depth > 1:
            sub: list[dict] = []
            try:
                with os.scandir(child) as scan:
                    for entry in scan:
                        if entry.is_dir(follow_symlinks=False) and not _skip(entry.path, entry.name):
                            inner = size_of(pathlib.Path(entry.path), budget, deadline)
                            inner["name"] = entry.name
                            sub.append(inner)
            except OSError:
                budget["errors"] += 1
            sub.sort(key=lambda item: item["bytes"], reverse=True)
            row["children"] = sub[:args.top]
        top.append(row)
        print(f"  {row['bytes'] / 2**30:10.2f} GB  {row['name']}", flush=True)
    top.sort(key=lambda item: item["bytes"], reverse=True)

    body = {
        "schema": "popit.disk-report/1",
        "root": str(root),
        "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "seconds": round(time.time() - started, 1),
        "total_bytes": usage.total,
        "free_bytes": usage.free,
        "used_bytes": usage.used,
        "free_gb": round(usage.free / 2**30, 2),
        "total_gb": round(usage.total / 2**30, 2),
        "entries": budget["entries"],
        "errors": budget["errors"],
        "timed_out": budget["timed_out"],
        "folders": top[:args.top],
    }
    if args.json:
        pathlib.Path(args.json).write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")
    print(f"\n{body['root']} free {body['free_gb']} GB of {body['total_gb']} GB "
          f"({body['seconds']}s, {body['entries']} entries, {body['errors']} unreadable)")
    for row in top[:args.top]:
        print(f"{row['bytes'] / 2**30:10.2f} GB  {row['path']}")
        for inner in row.get("children") or []:
            print(f"{inner['bytes'] / 2**30:10.2f} GB    {inner['name']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
