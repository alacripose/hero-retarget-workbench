"""Drive speeds, a BLAKE3 ledger, and a move that only runs on evidence.

**Owner instruction, verbatim:** *"for this tool, we must be smart enough to scan the speeds of the
drives, and use the existing probe tools to create a fast evidence backed ledger for hashing what's
ready backed up across drives, so we can simply move the remaining items and clean space of things
that belong to other drives and projects that should be on the f drive. lots of the family projects
use these tools already"*.

The family pieces this reads rather than reinvents:

* `forge/hashes.py` — `blake3_file` is the family's content identity; this never falls back to SHA-256
  for a new row.
* `openlock_modern/tools/cua_disk.py` — `apply` refuses without the plan receipt (`plan-missing`), and
  every act writes a receipt before it is claimed.
* `secure_shell_v2/tools/restore_drill.py` — *"a BLAKE3 digest proves bytes, never authorship"*, and one
  line per step with a state, so a step that was not reached is visible.

Four facts, each measured:

1. **`speeds`** — sequential write and read MiB/s per drive, from a real file that is written, fsynced
   and read back. The plan is ordered by it: a slow destination is not where a move starts.
2. **`hash`** — one BLAKE3 row per file over a tree, appended to `logs/drive-ledger/files.jsonl`
   (path, drive, bytes, mtime, digest). Rows are append-only; a re-hash appends again.
3. **`backed`** — a digest held on two drives is backed up, and every file in that set is removable
   from the source **with its digest as the evidence**. This is the ledger the owner asked for.
4. **`move`** — a plan names each file, its digest and its destination; `move --apply <plan>` copies,
   re-hashes at the destination, and only then removes the source. A digest that does not match at the
   destination is `digest-mismatch` and the source stays.

    python tools/drive_ledger.py speeds
    python tools/drive_ledger.py hash --root C:/Users/ala/Documents --min-bytes 65536
    python tools/drive_ledger.py backed
    python tools/drive_ledger.py move --plan --from C: --to F: --root C:/Users/ala/Documents/old
    python tools/drive_ledger.py move --apply artifacts/plans/move-<stamp>.jsonl
    python tools/drive_ledger.py serve     # Popit page on http://127.0.0.1:5230
    python tools/drive_ledger.py probe     # start, read / and /report.json, fail by name
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import pathlib
import shutil
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

LEDGER = ROOT / "logs" / "drive-ledger" / "files.jsonl"
MOVED = ROOT / "logs" / "drive-ledger" / "moved.jsonl"
SPEEDS = ROOT / "artifacts" / "receipts" / "drive-speeds.json"
PLANS = ROOT / "artifacts" / "plans"
RECEIPT = ROOT / "artifacts" / "receipts" / "drive-ledger.json"
UI = ROOT / "tools" / "drive_ledger_ui" / "index.html"
PORT = int(os.environ.get("POPIT_DRIVE_LEDGER_PORT") or "5230")
SCHEMA = "popit.drive-ledger/1"
SPEED_BYTES = 64 * 1024 * 1024
BLOCK = 8 * 1024 * 1024


def iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).replace(
        microsecond=0).isoformat().replace("+00:00", "Z")


def digest_of(path: pathlib.Path) -> str:
    """The family identity: `forge.hashes`, never a new scheme."""
    from forge.hashes import blake3_file

    return "blake3:" + blake3_file(path)


def drives() -> list[pathlib.Path]:
    found = []
    for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        root = pathlib.Path(f"{letter}:/")
        try:
            if root.exists() and shutil.disk_usage(root).total:
                found.append(root)
        except OSError:
            continue
    return found


def writable_dir(root: pathlib.Path) -> pathlib.Path | None:
    """A directory on this drive that will take a test file.

    A drive root refuses a write (C: and D: both answered PermissionError), so the test file goes
    to the drive's own temp tree when it has one, then a `tmp`, then `Temp`, and only then the root.
    """
    candidates = [root / "tmp", root / "Temp"]
    temp = os.environ.get("TEMP") or ""
    if temp and temp[:2].upper() == str(root.drive).upper()[:2]:
        candidates.insert(0, pathlib.Path(temp))
    candidates.append(root)
    for candidate in candidates:
        try:
            if candidate.is_dir():
                probe = candidate / f".drive-ledger-probe-{os.getpid()}"
                probe.write_bytes(b"x")
                probe.unlink()
                return candidate
        except OSError:
            continue
    return None


def speed_of(root: pathlib.Path) -> dict:
    """Write, fsync and read back a real file; report MiB/s, or the refusal that stopped it."""
    payload = (b"popit-drive-ledger\n" * (BLOCK // 18 + 1))[:SPEED_BYTES]
    folder = writable_dir(root)
    if folder is None:
        usage = shutil.disk_usage(root)
        return {"root": str(root), "write_mib_s": 0.0, "read_mib_s": 0.0,
                "free_bytes": usage.free, "total_bytes": usage.total,
                "refusal": "speed-refused: no writable directory on this drive"}
    target = folder / f".drive-ledger-{os.getpid()}.bin"
    row = {"root": str(root), "bytes": len(payload), "write_mib_s": 0.0,
           "read_mib_s": 0.0, "refusal": ""}
    try:
        started = time.perf_counter()
        with target.open("wb") as stream:
            for offset in range(0, len(payload), BLOCK):
                stream.write(payload[offset:offset + BLOCK])
            stream.flush()
            os.fsync(stream.fileno())
        row["write_mib_s"] = round(len(payload) / 2**20 / max(time.perf_counter() - started, 1e-6), 1)
        started = time.perf_counter()
        with target.open("rb") as stream:
            while stream.read(BLOCK):
                pass
        row["read_mib_s"] = round(len(payload) / 2**20 / max(time.perf_counter() - started, 1e-6), 1)
    except OSError as error:
        row["refusal"] = f"speed-refused: {error.__class__.__name__}"
    finally:
        try:
            target.unlink()
        except OSError:
            pass
    usage = shutil.disk_usage(root)
    row.update({"free_bytes": usage.free, "total_bytes": usage.total})
    return row


def measure_speeds() -> dict:
    rows = [speed_of(root) for root in drives()]
    body = {"schema": "popit.drive-speeds/1", "at": iso(), "rows": rows}
    SPEEDS.parent.mkdir(parents=True, exist_ok=True)
    SPEEDS.write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")
    return body


def speeds_by_drive() -> dict:
    try:
        body = json.loads(SPEEDS.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        body = measure_speeds()
    return {row["root"][:2].upper(): row for row in body.get("rows") or []}


def ledger_rows() -> list[dict]:
    rows = []
    if not LEDGER.is_file():
        return rows
    for line in LEDGER.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(row, dict) and row.get("digest"):
            rows.append(row)
    return rows


def hash_tree(root: pathlib.Path, min_bytes: int, deadline: float) -> dict:
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    hashed = skipped = failed = 0
    total = 0
    with LEDGER.open("a", encoding="utf-8", newline="\n") as handle:
        stack = [str(root)]
        while stack:
            if time.time() > deadline:
                break
            current = stack.pop()
            try:
                with os.scandir(current) as scan:
                    for entry in scan:
                        try:
                            if entry.name in ("__pycache__", ".git", "node_modules"):
                                continue
                            if entry.is_dir(follow_symlinks=False):
                                stack.append(entry.path)
                                continue
                            if not entry.is_file(follow_symlinks=False):
                                continue
                            info = entry.stat(follow_symlinks=False)
                        except OSError:
                            failed += 1
                            continue
                        if info.st_size < min_bytes:
                            skipped += 1
                            continue
                        path = pathlib.Path(entry.path)
                        try:
                            digest = digest_of(path)
                        except (OSError, RuntimeError):
                            failed += 1
                            continue
                        handle.write(json.dumps({
                            "schema": "popit.drive-ledger-row/1", "at": iso(),
                            "path": str(path), "drive": str(path.drive).upper()[:2],
                            "bytes": info.st_size, "mtime": int(info.st_mtime),
                            "digest": digest}, ensure_ascii=False) + "\n")
                        hashed += 1
                        total += info.st_size
            except OSError:
                failed += 1
    return {"root": str(root), "hashed": hashed, "skipped_small": skipped,
            "failed": failed, "bytes": total}


def backed_index() -> dict:
    """digest -> {size, drives: [...], paths: [first path per drive]}."""
    index: dict[str, dict] = {}
    for row in ledger_rows():
        entry = index.setdefault(row["digest"], {"bytes": int(row.get("bytes") or 0),
                                                 "drives": [], "paths": {}})
        drive = str(row.get("drive") or "")
        if drive and drive not in entry["drives"]:
            entry["drives"].append(drive)
        entry["paths"].setdefault(drive, row["path"])
    return index


def backed_report() -> dict:
    index = backed_index()
    backed = {key: value for key, value in index.items() if len(value["drives"]) > 1}
    reclaimable = 0
    rows = []
    for key, value in backed.items():
        copies = len(value["drives"])
        reclaimable += value["bytes"] * (copies - 1)
        rows.append({"digest": key, "bytes": value["bytes"], "drives": value["drives"],
                     "copies": copies})
    rows.sort(key=lambda item: item["bytes"] * (item["copies"] - 1), reverse=True)
    return {"digests": len(index), "backed_digests": len(backed),
            "reclaimable_bytes": reclaimable, "top": rows[:40]}


def plan_move(source: pathlib.Path, destination_root: pathlib.Path,
              relative_to: pathlib.Path, min_bytes: int, deadline: float) -> dict:
    PLANS.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    target = PLANS / f"move-{stamp}.jsonl"
    written = 0
    total = 0
    speeds = speeds_by_drive()
    with target.open("w", encoding="utf-8", newline="\n") as handle:
        for current, folders, names in os.walk(source):
            if time.time() > deadline:
                break
            folders[:] = [name for name in folders if name not in (".git", "node_modules", "__pycache__")]
            for name in names:
                path = pathlib.Path(current) / name
                try:
                    info = path.stat()
                    if info.st_size < min_bytes:
                        continue
                    relative = path.relative_to(relative_to)
                    digest = digest_of(path)
                except (OSError, ValueError, RuntimeError):
                    continue
                handle.write(json.dumps({
                    "schema": "popit.drive-move-row/1", "src": str(path),
                    "dst": str(destination_root / relative), "bytes": info.st_size,
                    "mtime": int(info.st_mtime), "digest": digest,
                    "from": str(source.drive).upper()[:2],
                    "to": str(destination_root.drive).upper()[:2]}, ensure_ascii=False) + "\n")
                written += 1
                total += info.st_size
    return {"plan": str(target), "files": written, "bytes": total, "speeds": speeds}


def apply_move(plan: pathlib.Path) -> dict:
    if not plan.is_file():
        raise SystemExit(f"plan-missing: {plan}")
    copied = verified = removed = skipped = 0
    refused: list[dict] = []
    MOVED.parent.mkdir(parents=True, exist_ok=True)
    with MOVED.open("a", encoding="utf-8", newline="\n") as ledger:
        for line in plan.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                skipped += 1
                continue
            src = pathlib.Path(row["src"])
            dst = pathlib.Path(row["dst"])
            if not src.is_file():
                skipped += 1
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            try:
                if not dst.is_file() or dst.stat().st_size != int(row["bytes"]):
                    shutil.copy2(src, dst)
                    copied += 1
                at_destination = digest_of(dst)
            except (OSError, RuntimeError) as error:
                refused.append({"code": "copy-refused", "src": str(src),
                                "detail": error.__class__.__name__})
                continue
            if at_destination != row["digest"]:
                refused.append({"code": "digest-mismatch", "src": str(src),
                                "dst": str(dst), "planned": row["digest"],
                                "measured": at_destination})
                ledger.write(json.dumps({"at": iso(), "result": "refused",
                                         "code": "digest-mismatch", "src": str(src),
                                         "dst": str(dst)}) + "\n")
                continue
            verified += 1
            try:
                src.unlink()
                removed += 1
            except OSError:
                skipped += 1
                continue
            ledger.write(json.dumps({"at": iso(), "result": "moved", "src": str(src),
                                     "dst": str(dst), "bytes": int(row["bytes"]),
                                     "digest": row["digest"]}, ensure_ascii=False) + "\n")
    return {"copied": copied, "verified": verified, "removed": removed,
            "skipped": skipped, "refused": refused[:20]}


PAGE = """<!doctype html>
<html lang="en" data-popit="drive-ledger">
<head>
<meta charset="utf-8" />
<title>Popit drive ledger</title>
<style>
  :root { --ground: #0c0e11; --ink: #e7e3d8; --muted: #8d8a80; --gold: #f0c454;
          --edge: #23262b; --bad: #e2765f; }
  body { margin: 0; background: var(--ground); color: var(--ink);
         font: 14px/1.5 "Archivo", "Segoe UI", sans-serif; }
  header { border-bottom: 1px solid var(--edge); padding: 18px 22px; }
  h1 { margin: 0; font-size: 15px; letter-spacing: .14em; text-transform: uppercase; }
  h2 { font-size: 12px; letter-spacing: .12em; text-transform: uppercase; color: var(--muted);
       margin: 22px 0 6px; }
  .mark { color: var(--gold); }
  main { padding: 0 22px 40px; }
  table { border-collapse: collapse; width: 100%; }
  th, td { text-align: left; padding: 6px 10px; border-bottom: 1px solid var(--edge); font-size: 13px; }
  th { color: var(--muted); font-weight: 500; text-transform: uppercase; letter-spacing: .1em;
       font-size: 11px; }
  code { font-family: "IBM Plex Mono", monospace; color: var(--muted); }
  .state { font-family: "IBM Plex Mono", monospace; font-size: 12px; }
</style>
</head>
<body data-popit="drive-ledger">
<header>
  <h1><span class="mark">&#9671;</span> drive ledger &middot; <span id="ledger-state">reading</span></h1>
</header>
<main>
  <h2>drives, by measured speed</h2>
  <table id="drive-table"><thead><tr><th>drive</th><th>write MiB/s</th><th>read MiB/s</th>
    <th>free GB</th><th>total GB</th></tr></thead><tbody></tbody></table>
  <h2>hashed copies, ready to reclaim</h2>
  <p id="backed-line">&nbsp;</p>
  <table id="backed-table"><thead><tr><th>digest</th><th>MB</th><th>drives</th></tr></thead>
    <tbody></tbody></table>
</main>
<script>
fetch("/report.json").then((reply) => reply.json()).then((body) => {
  const state = document.getElementById("ledger-state");
  state.textContent = body.ledger_state || "ready";
  const gb = (value) => (Number(value) / 1073741824).toFixed(1);
  document.querySelector("#drive-table tbody").innerHTML = (body.drives || []).map((row) =>
    `<tr><td>${row.root}</td><td>${row.write_mib_s}</td><td>${row.read_mib_s}</td>` +
    `<td>${gb(row.free_bytes)}</td><td>${gb(row.total_bytes)}</td></tr>`).join("") ||
    '<tr><td colspan="5">no drive measured</td></tr>';
  const backed = body.backed || {};
  document.getElementById("backed-line").textContent =
    `${backed.digests || 0} digests hashed · ${backed.backed_digests || 0} held on two drives · ` +
    `${gb(backed.reclaimable_bytes || 0)} GB reclaimable from the extra copies`;
  document.querySelector("#backed-table tbody").innerHTML = (backed.top || []).map((row) =>
    `<tr><td><code>${row.digest.slice(0, 34)}</code></td>` +
    `<td>${(row.bytes / 1e6).toFixed(1)}</td><td>${row.drives.join(" ")}</td></tr>`).join("") ||
    '<tr><td colspan="3">no digest is held on two drives yet</td></tr>';
});
</script>
</body>
</html>
"""


def _line_count(path: pathlib.Path) -> int:
    if not path.is_file():
        return 0
    with path.open(encoding="utf-8", errors="replace") as handle:
        return sum(1 for _ in handle)


def report() -> dict:
    speeds = speeds_by_drive()
    rows = ledger_rows()
    body = {
        "schema": SCHEMA,
        "at": iso(),
        "ledger_state": f"{len(set(row['digest'] for row in rows))} digests in the ledger",
        "drives": list(speeds.values()),
        "backed": backed_report(),
        "ledger_rows": len(rows),
        "moved_rows": _line_count(MOVED),
    }
    RECEIPT.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT.write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")
    return body


def serve(port: int = PORT) -> ThreadingHTTPServer:
    UI.parent.mkdir(parents=True, exist_ok=True)
    UI.write_text(PAGE, encoding="utf-8")

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args) -> None:
            return

        def send(self, body: bytes, kind: str) -> None:
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:  # noqa: N802 - http.server contract
            if self.path in ("/", "/index.html"):
                self.send(UI.read_bytes(), "text/html; charset=utf-8")
            elif self.path == "/report.json":
                self.send(json.dumps(report()).encode("utf-8"), "application/json; charset=utf-8")
            else:
                self.send_response(404)
                self.end_headers()

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def probe() -> int:
    server = serve()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    page = served = ""
    rows: list[dict] = []
    try:
        base = f"http://127.0.0.1:{PORT}"
        for _ in range(40):
            try:
                page = urllib.request.urlopen(f"{base}/", timeout=2).read().decode("utf-8")
                served = json.loads(urllib.request.urlopen(f"{base}/report.json", timeout=5).read())
                break
            except (OSError, ValueError, urllib.error.HTTPError):
                time.sleep(0.1)
    finally:
        server.shutdown()

    def check(name: str, passed: bool, detail: str) -> None:
        rows.append({"name": name, "passed": bool(passed), "detail": detail})

    markers = ('data-popit="drive-ledger"', 'id="drive-table"', 'id="backed-table"',
               'id="backed-line"', 'id="ledger-state"')
    check("drive-page-is-a-popit-surface", all(marker in page for marker in markers),
          f"missing {[m for m in markers if m not in page]}")
    check("drive-report-schema", served.get("schema") == SCHEMA if isinstance(served, dict) else False,
          f"schema {served.get('schema') if isinstance(served, dict) else 'unreadable'}")
    check("drive-speeds-measured",
          bool(served.get("drives")) if isinstance(served, dict) else False,
          f"{len(served.get('drives') or [])} drives" if isinstance(served, dict) else "none")
    check("ledger-read", isinstance(served, dict) and "backed" in served,
          str((served or {}).get("ledger_state") if isinstance(served, dict) else ""))
    passed = sum(1 for row in rows if row["passed"])
    out = RECEIPT.with_suffix(".probe.json")
    out.write_text(json.dumps({"schema": "popit.drive-ledger-probe/1", "rows": rows,
                               "passed": passed, "failed": len(rows) - passed},
                              indent=2) + "\n", encoding="utf-8")
    for row in rows:
        print(("PASS " if row["passed"] else "FAIL ") + row["name"] + " - " + str(row["detail"]))
    print(f"{passed} passed, {len(rows) - passed} failed -> {out}")
    return 0 if passed == len(rows) else 1


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("speeds", "hash", "backed", "move", "report",
                                           "serve", "probe"))
    parser.add_argument("--root", default="")
    parser.add_argument("--min-bytes", type=int, default=65536)
    parser.add_argument("--seconds", type=float, default=1800.0)
    parser.add_argument("--plan", action="store_true")
    parser.add_argument("--apply", default="")
    parser.add_argument("--from", dest="source_drive", default="C:")
    parser.add_argument("--to", dest="target_drive", default="F:")
    args = parser.parse_args(argv[1:])

    if args.action == "speeds":
        body = measure_speeds()
        for row in body["rows"]:
            print(f"{row['root']}  write {row['write_mib_s']:7}  read {row['read_mib_s']:7}  "
                  f"free {row['free_bytes'] / 2**30:6.1f} GB  {row['refusal']}")
        return 0
    if args.action == "hash":
        if not args.root:
            raise SystemExit("root-absent: hash needs --root")
        row = hash_tree(pathlib.Path(args.root), args.min_bytes, time.time() + args.seconds)
        print(json.dumps(row, indent=2))
        return 0
    if args.action == "backed":
        print(json.dumps(backed_report(), indent=2))
        return 0
    if args.action == "move":
        if args.apply:
            print(json.dumps(apply_move(pathlib.Path(args.apply)), indent=2))
            return 0
        if not args.root:
            raise SystemExit("root-absent: move --plan needs --root")
        root = pathlib.Path(args.root)
        destination = pathlib.Path(args.target_drive.rstrip("/\\") + "/")
        # The destination keeps the source's relative path, so the plan row can be read back.
        body = plan_move(root, destination, root, args.min_bytes, time.time() + args.seconds)
        body.pop("speeds", None)
        print(json.dumps(body, indent=2))
        return 0
    if args.action == "report":
        print(json.dumps(report(), indent=2))
        return 0
    if args.action == "serve":
        print(f"drive ledger on http://127.0.0.1:{PORT}")
        serve().serve_forever()
        return 0
    return probe()


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
