A deletion ran with no manifest. `tools/reclaim_report.py --apply` (first version) emptied each `safe`
category with `shutil.rmtree(entry, ignore_errors=True)` and wrote its receipt afterwards; the tool call
returned *"Local operation outcome is unknown"*, so the receipt never ran and the only record of the act
was the disk.

Measured after: `<home>\AppData\Local\Temp` 3.73 GB → 0.06 GB, C: free 3.42 → 7.08 GB,
`C:\Windows\SoftwareDistribution\Download` 13.48 GB measured before and the largest five entries 5.12 GB
after. About 3.7 GB of temp left with no file named.

- **Owner ruling, same day, verbatim:** *"you are not authorized to destroy or otherwise entertain
  removing wsl data. the cleanup must come from other things and it cannot blindly delete files which
  much have evidence"*.
- **The fix is ordering, not diligence.** `--plan` writes one row per file (path, bytes, mtime,
  category) to `artifacts/receipts/reclaim-manifest-<stamp>.jsonl`; `--apply <manifest>` removes only
  rows that still match; every removal appends its own row to `logs/reclaim/removed.jsonl` before the
  next is attempted. A run cut in the middle now leaves the rows it got through.
- **Refusals by name:** `manifest-missing`, `row-mismatch`, `path-outside-category`, `wsl-protected`.
  WSL (`AppData/Local/Packages`), Docker's disk and `AppData/Local/wsl` are verdict `protected`, are
  measured and named, and are never in a manifest.
- **The 3.7 GB is not reconstructable** and is recorded as unauditable rather than described as safe.
- **Probe:** `data/probes/2026-11-26-blind-deletion-without-evidence.md`; row
  `logs/authority/2026-11-26-blind-deletion-without-evidence.jsonl`.
