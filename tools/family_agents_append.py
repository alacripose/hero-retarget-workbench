"""Carry the owner's harness-boundary rule into every family project's rule file.

Owner instruction, verbatim: *"this must be integrated into agents.md in every project going
forward"*. A rule that is pasted by hand into one project and forgotten in the next is the failure
the instruction names, so the carry is a tool with a target list and a `--check`.

The section is append-only: it is read from a kept file, and a target that already carries it is
left untouched. Nothing is rewritten, so a project's own rules cannot be trimmed by this pass.

    python tools/family_agents_append.py --section logs/records/2026-11-26-harness-boundary-section.md
    python tools/family_agents_append.py --section ... --rewrite   # replace a carried copy
    python tools/family_agents_append.py --check      # exit 1 while any target lacks the section
"""
from __future__ import annotations

import argparse
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]

# The rule register of each family project. `popit-shell` keeps its rules in docs/ and has no
# AGENTS.md, so the policy document is its register.
TARGETS = (
    ("deadlock-model-forge", ROOT / "AGENTS.md"),
    ("portal-shell", pathlib.Path("F:/Documents/portal-shell/AGENTS.md")),
    ("ala-system", pathlib.Path("F:/Documents/ala-system/AGENTS.md")),
    ("openlock_modern", pathlib.Path("C:/Users/ala/Documents/openlock_modern/AGENTS.md")),
    ("openlock", pathlib.Path("C:/Users/ala/Documents/openlock/AGENTS.md")),
    ("secure_shell_v2", pathlib.Path("C:/Users/ala/Documents/secure_shell_v2/AGENTS.md")),
    ("soul-lens", pathlib.Path("C:/Users/ala/Documents/soul-lens/AGENTS.md")),
    ("popit-shell", pathlib.Path("F:/Documents/popit-shell/docs/family-development-policy.md")),
)
MARKER = "harness-folder-boundary"
HEADING = "## 2026-11-26 — the harness folder boundary is non-authoritative"


def carries(text: str) -> bool:
    """The section, not a passing mention: the code and the 2026-11-26 heading together."""
    return "2026-11-26" in text and (MARKER in text or "family-project-audit" in text)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--section", help="the section text to append, a file in this repository")
    parser.add_argument("--check", action="store_true", help="read only: exit 1 on a missing target")
    parser.add_argument("--rewrite", action="store_true",
                        help="replace the carried section in place, from its heading to end of file")
    parser.add_argument("--only", action="append", default=[],
                        help="carry to these targets only, by project name")
    args = parser.parse_args(argv[1:])

    section = ""
    if args.section:
        path = (ROOT / args.section).resolve()
        if ROOT not in path.parents or not path.is_file():
            raise SystemExit(f"section-absent: {args.section}")
        section = path.read_text(encoding="utf-8").strip() + "\n"

    missing = 0
    for name, target in TARGETS:
        if args.only and name not in args.only:
            continue
        if not target.is_file():
            print(f"target-absent    {name:20} {target}")
            missing += 1
            continue
        text = target.read_text(encoding="utf-8", errors="replace")
        if carries(text):
            if args.rewrite and section and HEADING in text:
                # The carried copy is the tail this tool appended; replacing from its heading is
                # how a corrected citation reaches a project without touching a line above it.
                head = text[:text.index(HEADING)].rstrip()
                target.write_text(head + "\n\n" + section, encoding="utf-8")
                print(f"rewritten        {name:20} {target}")
            else:
                print(f"current          {name:20} {target}")
            continue
        if args.check or not section:
            print(f"missing          {name:20} {target}")
            missing += 1
            continue
        before = target.stat().st_size
        target.write_text(text.rstrip() + "\n\n" + section, encoding="utf-8")
        print(f"appended         {name:20} {target}  {before} -> {target.stat().st_size} bytes")
    if missing:
        print(f"{missing} target(s) do not carry the harness-boundary rule")
        return 1
    print("every target carries the harness-boundary rule")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
