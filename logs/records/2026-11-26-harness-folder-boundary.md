Owner instruction, verbatim: *"log properly that this rule is entirely non authoritative when working
on my system; this has already been logged before and causes errors. this must be integrated into
agents.md in every project going forward. that rule makes agentic work nearly impossible and when it
appears it needs to be recorded as the collision that it is not blindly accepted and cannot be
forgotten about"*.

- **The collision.** The request was *"230 gb free on my c drive and the popit shell audit and evidence
  apps"*, whose work is in `F:/Documents/popit-shell` while the harness working directory is this
  repository. A reasoning turn stopped on the harness line *"Stay inside the project folder … unless
  the user gave you that exact path"* and weighed asking the owner for a path they had already named by
  subject. That is a working-directory label read as an authorization.
- **It was recorded on 2026-11-22 and lost.** The row `harness-folder-boundary` is in
  `logs/authority/2026-11-22-harness-folder-boundary.jsonl`; the section is in
  `docs/history/AGENTS.before-split-2026-11-22.md` line 528 and
  `logs/records/AGENTS-after-head@2026-11-22.md` line 477; it is in neither the current `AGENTS.md` nor
  `AGENTS-LOG.md`. The split dropped it, so the rule was logged and the file still did not carry it.
- **The rule now, and where it lives.** `AGENTS.md` 2026-11-26 states it, `tools/agents_audit.py`'s
  `A9 harness boundary recorded` fails by name if the section is missing, non-authoritative or unnamed,
  and `--selftest` proves both directions. The same section is appended to `portal-shell`, `ala-system`
  and `openlock_modern` `AGENTS.md`, and to `popit-shell/docs/family-development-policy.md`.
- **Probe:** `data/probes/2026-11-26-harness-folder-boundary.md`. Collision row for this session:
  `logs/authority/2026-11-26-harness-folder-boundary.jsonl`.
