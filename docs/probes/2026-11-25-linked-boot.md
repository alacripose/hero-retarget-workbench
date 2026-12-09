# 2026-11-25 — the strip boots once the content packs it omitted are linked

**What failed before.** A strip of 3,973 files / 2,737,643,455 bytes (citadel `panorama`, `materials`,
`maps`, `models`, `_vrad3`) still exited in ~4 s with `deadlock_2026_1125_102604_0_error.mdmp` and wrote
no `game/citadel/console.log`, while the SDK's own tree booted on the same launcher arguments and
`VPROJECT=1`. Every one of the SDK's 116 client DLLs was already present, so the gap was content, not
binaries.

**What the trees differ by.** The strip had `game/{_toolsettings,bin,citadel,citadel_addons}` and nothing
else. The SDK has, besides those, `game/core`, `game/scripts`, `game/models`, `game/bin_server`, and — inside
`citadel` — `scripts`, `shaders`, `resource`, `surfaceproperties`, `particles`, `soundevents`, `events`,
`animation`, `animgraphs`, `pulse`, `scenes`, `vmmd`, `smartprops`, `textures`, `dev`, `addons`, `bin`, plus
the loose `steam.inf` and `toolscenelightrigs.vdata_c`. `game/core` is a pack the engine mounts at start, so
its absence is the first thing that can kill the process before logging exists.

**The measurement, without another 20-minute copy.** `tools/client13.py link` junctions SDK paths into the
strip and records each one in `artifacts/receipts/link.json` (`links.json` beside the strip). Twenty
directories were linked and two files copied:

```
game/core game/scripts game/models
game/citadel/{scripts,shaders,resource,surfaceproperties,particles,soundevents,events,
              animation,animgraphs,pulse,scenes,vmmd,smartprops,textures,dev,addons,bin}
game/citadel/steam.inf  game/citadel/toolscenelightrigs.vdata_c
```

**Result.** `python tools/client13.py launch --seconds 60` → `LAUNCH pid=932 alive_at_end=True`, and
`python tools/witness.py --window "Deadlock CSDK13"` → `WITNESS present driver=cua-2 window='Deadlock
CSDK13' 1296x759`, capture kept at `artifacts/witness/deadlock-csdk13-20261125-103020-082.png`. The window
title is an exact match, not a substring; the Discord capture from the earlier pass is the example of the
wrong witness this check exists to avoid.

**What this does not yet claim.** The strip is not self-contained: those 20 paths are junctions into
`<home>\Downloads\Reduced_CSDK_13`, and `links.json` names every one. The set is also not minimal —
it was chosen from the tree diff, not bisected. The next pass removes links in groups and relaunches, and
whatever a relaunch proves unnecessary is recorded as unnecessary rather than kept.
