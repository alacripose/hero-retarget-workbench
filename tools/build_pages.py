"""Write the landing page pins from forge.page_content and check pages with the family page writer.

    python tools/build_pages.py
    python tools/build_pages.py --writer <devkit-example> --check --audit

The pins are registered at landing/index.pins.json. The family page writer emits every page from
those pins: landing/index.html is the landing page and build, status and faq are named pages in the
same set. --check refuses a page on disk that is not what the pins render, and --audit checks the
family contour contract on the emitted page.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from forge import page_content as pages

PINS = ROOT / "landing" / "index.pins.json"


def page_targets():
    targets = [("", ROOT / "landing" / "index.html")]
    for name in pages.LANDING_PAGES:
        targets.append((name, ROOT / "landing" / f"{name}.html"))
    return targets


def write_pins():
    PINS.parent.mkdir(parents=True, exist_ok=True)
    PINS.write_text(json.dumps(pages.landing_pins(), indent=2) + "\n", encoding="utf-8")
    return PINS


def run_writer(writer, arguments):
    result = subprocess.run([str(writer), *arguments], capture_output=True, text=True)
    text = result.stdout.strip() or result.stderr.strip()
    try:
        payload = json.loads(text)
    except Exception:
        payload = {"held": False, "raw": text[:400]}
    print(json.dumps(payload, sort_keys=True), flush=True)
    return result.returncode == 0 and bool(payload.get("held"))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--writer", default="", help="path to the pinned family page writer binary")
    parser.add_argument("--check", action="store_true", help="refuse a page that is not the pins output")
    parser.add_argument("--audit", action="store_true", help="audit every emitted page for the family contour")
    args = parser.parse_args(argv)
    pins = write_pins()
    print(f"page pins: {pins.relative_to(ROOT).as_posix()}", flush=True)
    if not args.writer:
        if args.check or args.audit:
            raise SystemExit("build-pages-needs-writer: pass --writer")
        return 0
    ok = True
    for name, out in page_targets():
        command = ["page", "--pins", str(pins), "--out", str(out)]
        if name:
            command += ["--page", name]
        if args.check:
            ok = run_writer(args.writer, command + ["--check"]) and ok
        else:
            ok = run_writer(args.writer, command) and ok
        if args.audit:
            ok = run_writer(args.writer, ["page", "--audit", str(out)]) and ok
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
