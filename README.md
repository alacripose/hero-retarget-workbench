# Hero Retarget Workbench

A Blender 5.4 addon and small Python core for porting a custom model onto a
live Deadlock hero.

The hero is always taken from the current live game with Source 2 Viewer. The
addon handles the custom model, fitting, retargeting, and materials. CSDK13 is
the compiler. The hero vmdl is not parsed, rebuilt, or edited by the normal
workbench: it is copied byte-for-byte to the compiler handoff. The one named
exception is the old-addon migration, which transplants exact old top-level
sections into a new merged vmdl; see `TICKET-0009`.

## Public landing page

The public page is [landing/index.html](landing/index.html). It is the family
web-dark dossier for the addon: the live-build workbench, the measured Haze
readings, the hard boundaries, and the install path. The native Blender panel
keeps Blender's own controls.

GitHub Pages publishes the committed `landing/` folder at
https://alacripose.github.io/hero-retarget-workbench/ after the `CI and release`
workflow succeeds on `main`. `.github/workflows/pages.yml` does not render or
edit a page; the pages job in `ci.yml` generates and checks them.

## What is here

| Path | Purpose |
|---|---|
| `blender/hero_retarget_workbench/` | Blender addon: hero picker, custom import, collection-scoped parts, per-slot materials, fit, retarget, stage, compile |
| `forge/` | Live path detection, S2V wrapper, axis transforms, name matching, staging, compiler invocation, old-addon migration |
| `tools/project.py` | Command surface: `doctor`, `heroes`, `extract`, `update-addon`, `stage`, `compile`, `gate`, `status`, `selftest` |
| `tools/build_addon.py` | Build the self-contained addon zip for Blender's Add-ons installer |
| `tickets/` | Work contracts and acceptance evidence |
| `ledger/` | Append-only command/evidence rows and gate state |
| `STATUS.md` | Generated capability and gate state; never hand-edited |
| `tools/vpk_tracker.py` | Snapshot and compare every `*_dir.vpk`; historical baselines come from depot manifests |

## VPK version tracker

The tracker reads every directory VPK in `game/citadel` through Source 2
Viewer. A snapshot keeps each entry's path, CRC, stored size, archive chunk and
offset, plus the chunk files' sizes and hashes, so a diff can show both file
changes and VPK repacking. It does not parse, rebuild or write a VPK.

### Launch it

Double-click **`Launch-VPK-Tracker.cmd`** on Windows. It finds Python, starts the
server if it is not already running, reuses a healthy one, and opens
`http://127.0.0.1:8765/`. The page's **Launcher** has three actions: snapshot the
installed game, fetch a historical build, or sign in to Steam.

The server watches the installed build while it is open. It waits for the VPKs
and `steam.inf` to settle, rechecks them before writing, and starts a new
snapshot only when the previous local snapshot no longer matches. A patch that
arrives during another job waits for that job; a change during S2V reading
aborts the snapshot instead of recording a half-updated build. The footer chip
shows the state and the change table follows the new snapshot automatically.

**History** lists captured snapshots as versions with per-version added /
removed / changed counts, and lists upstream Deadlock builds from the public
`SteamTracking/GameTracking-Deadlock` commit history. The public build list is
read-only; fetching one uses its manifest ID from that commit and needs the
saved Steam login. The GameTracking link opens the same compare surface the
list is derived from.

A local snapshot is a comparison point, not the historical baseline:

```bash
python tools/vpk_tracker.py snapshot --wait-stable
python tools/vpk_tracker.py list
python tools/vpk_tracker.py serve --port 8765
```

`--wait-stable` waits for two matching file signatures and aborts without
writing if a VPK or `steam.inf` changes while S2V reads. `serve --no-watch`
turns the live watcher off for a one-off inspection.

For a build the game is not installed at, address its depot manifest. The
fetch is one SteamFileDownloader run for every target; only `*_dir.vpk` and
`steam.inf` are downloaded, never the archive chunks:

```bash
python tools/vpk_tracker.py login
python tools/vpk_tracker.py snapshot --manifest 1422456:322100466064667547
python tools/vpk_tracker.py snapshot --manifest 1422456:322100466064667547 --manifest 1422456:2884704357985063041
```

The login is a one-time QR scan with the Steam mobile app; the tracker never
asks for or stores a password. SteamFileDownloader is built locally at
`artifacts/tools/sfd/SteamFileDownloader.exe`; pass `--sfd` to use another
copy. Manifests are cached under `artifacts/vpk-tracker/depots/<depot>/<manifest>`
and are reused. Steam may refuse a very old manifest even to an owning account;
the tracker reports `steam-no-access` rather than falling back to the local
install.

The UI labels a downloaded snapshot as **Steam** and a local capture as
**Local**. Compare any two snapshots from the timeline or the History panel; a
snapshot with no predecessor is the starting inventory, not a list of newly
added files.

## Requirements

- Deadlock installed through Steam (currently observed build **6863**, version
  date **Nov 18 2026**; upstream build **6864** is listed in History).
- Source 2 Viewer CLI, selected in the addon's **Setup** panel.
- Blender 5.4 with **PulseSrcOps** enabled (DMX import/export) and SourceIO
  available (Source 2 assets). Observed: PulseSrcOps 2.1.2, SourceIO 5.5.2.
- A reduced CSDK13 install with `game/bin/win64/resourcecompiler.exe`, selected
  in the addon's **Setup** panel.
- BLAKE3 1.0.11 for proof identity and stage evidence. The built addon carries
  the vendored Windows extension; the checkout install is declared in
  `requirements.txt`. There is no SHA-256 fallback for new proof identity.

The addon stores the Deadlock install, Source 2 Viewer CLI, CSDK13 root, and
workspace on the scene. They are saved in the `.blend`; use **File → Defaults →
Save Startup File** to make them the default for new files. No machine-specific
folder is a built-in default. The headless `tools/project.py` command still
accepts `DEADLOCK_GAME`, `S2V_CLI`, `BLENDER`, and `CSDK13_ROOT` as explicit
overrides.

## Build and install the Blender addon

The addon can be installed without keeping this checkout. Build a self-contained
zip:

```bash
python tools/build_addon.py
```

The builder reads the version from `bl_info` and writes
`dist/hero_retarget_workbench-<version>.zip`. The archive carries the `forge/` core,
so the installed addon does not import from the checkout. Runtime files go to
Blender's user data directory.

In Blender 5.4, open Preferences → Add-ons, choose **Install from Disk**, and
select the zip. Enable **Hero Retarget Workbench**, then enable **PulseSrcOps**.
SourceIO is needed only for compiled Source 2 assets. The live DMX path does not
use it.

For development from this checkout, add `blender/` as a script directory instead;
the addon then uses the checkout's `forge/` package and writes under the checkout.

The workbench is in **3D Viewport → Sidebar → Deadlock** and, one page at a time,
in a surface with a page selector: Setup, Source, Parts, Cloth, Skeleton, Rules,
Animations, Compare, Weights, Handoff. Each page draws the same panel as the
sidebar, so the two never disagree.

Which surface that is depends on the build. Blender can only register an add-on
editor type on builds with the custom-space patch (PR 165087). There the add-on
registers the **Hero Retarget Workbench** editor and the sidebar's **Open the
Workbench editor** button switches the current area to it; that button uses the
same area switch as the editor-type menu, so it also works on patch builds whose
menu does not list custom spaces. Every other build, including the stock daily,
gets the same pages in **Properties → Scene → Hero Retarget Workbench** and the
button reads **Open the Workbench page** instead. The Properties page sits after
Blender's own Scene panels (an add-on cannot reorder those), so scroll to it once
and it stays where you left it.

Opened from the zip, the add-on names its surface in the panel: the editor build
shows **Open the Workbench editor**, a build without editor types says so in one
line rather than leaving a Properties tab that looks like the old sidebar. On a
PR 165087 build, use the patch build from
<https://builder.blender.org/download/patch/PR165087>.

### Set the tool paths once

1. Open the **Setup** subpanel.
2. Set **Deadlock install** to the Steam `Deadlock` folder, **Source 2 Viewer
   CLI** to `Source2Viewer-CLI.exe` (not the `Source2Viewer.exe` GUI), and
   **CSDK13** to the folder containing
   `game/bin/win64/resourcecompiler.exe`.
3. Press **Detect installed** to fill any blank field from Steam, `PATH`, or the
   environment. A value you set is never replaced by another install.
4. Save the `.blend`. To apply the same paths to every new file, use
   **File → Defaults → Save Startup File** after setting them.

The Setup fields are scene properties, not a launcher script. A teammate with a
newer Deadlock build or a different drive updates the fields in their own file.

### Cloth: the hero's other meshes and its chains

A hero extraction is several meshes, not one. Importing a hero now imports every
mesh DMX beside the body onto the same armature: Shiv arrives with `shiv_hair3`,
`shiv_jacket4`, `shiv_glasses2` and `shiv_gun1` alongside `shiv_body`, all skinned
to the hero skeleton. **Cloth → Hero parts** re-runs that import for a file added
to the folder later; **Cloth → Chains** groups the skeleton's numbered bones into
chains (`coat_0..coat_3`, `sleeve_L`, `hair_01`), with segments and first bone.

**Importing a hero builds its cloth.** The import scans the chains and runs the
same chain-to-cloth build the buttons run, so a fresh Shiv arrives with his hair
and jacket already simulated rather than merely present. A chain becomes one
vertex group per chain bone on the cloth part skinned to it (existing weights
kept, missing groups created empty, nothing invented), a `DMF_pin_<chain>` pin
group from the first chain segment that has vertices, an ordered
`DMF <chain> chain` armature in a `DMF Cloth` collection, and a cloth modifier
after the armature modifier so the cloth hangs from the posed mesh.

Blender allows one cloth simulation per object: a second Cloth modifier is
refused, so every chain on a mesh pins through that mesh's one simulation, named
after its main chain. On Shiv that is `shiv_jacket4` with `DMF Cloth coat`
(`coat` 932 pinned vertices, `sleeve_L` 388, `sleeve_R` 176) and `shiv_hair3`
with `DMF Cloth hair` (`hair` 434, `collar_back` 436). Chains whose weights live
only on the body (`collar_L`, `collar_R`) are named but not simulated; the page
lists why instead of building a cloth over the whole hero. **Build cloth on this
chain** re-runs one chain by hand when a file arrives later.

Cloth constraint nodes and their modeldoc sections are not authored here: the
page imports the meshes, names the chains, and builds Blender cloth from the
imported skinning. It says that in the panel rather than implying the other half
exists.

### Tails: any hero's chain, not only the two imported rigs

**Animations → Tails** scans the imported hero, the custom rig, every live hero
skeleton in the VPK, one representative skeleton per sibling S2V extraction, and
an optional extra folder. The live pass asks S2V for the small `vnmskel_c` files
under `models/heroes_`, not a full model extraction, so it covers heroes that were
never decompiled by hand. That extraction runs in the background; a cached roster
refreshes when the VPK changes. Tail bones are read from the DMX header, so a hero
whose tail lives only in its AG1/AG2 animations still appears.

Names are token-aware and classify real tails, not hair or clothing:
`a_hair_braid`, `ponytail`, `coattail`, `cloak_tail`, `brow_detail` and
`weapon_target_tail` are left out. `owl_tail`, `cat_tail`, `tailA`, `tail_0` and
`pigeon_tail` remain. This is the fix for Gen Man/Hornet tiles that were never
tails and for the live heroes the first extracted-folder scan never reached.

Each discovered chain is a tile with a generated preview of its rest shape, in a
three-column grid of small previews rather than two stretched panes. Select a tile
and press **Add tail to N clips**. The automatic pass appends that source's tail
rest bones to the current hero skeleton, imports every gameplay `clips/*.vnmclip`
whose source DMX exists, matches the source extraction's own clips by label, and
keys the source tail bones into each hero action. It runs one clip per timer step,
so a long clip list does not freeze the window. Clips without a same-named source
clip are counted and left alone rather than guessed.

This is the normal path for a hero that has no tail of its own, such as Werewolf's
tail on Shiv. The source's clips stay inside that source's extraction; the pass
does not take a same-named clip from an unrelated hero. **Manual channel map**
keeps the old per-bone pairing and single-clip writes as an advanced fallback,
not as a required sequence. Loading a tile before the hero is imported is allowed:
the preview is available immediately and the automatic pass waits for the hero and
its imported clips.

The pass also prepares the compile skeleton from the body armature **with its
skinned mesh**, so the appended tail keeps the body's rest orientation. It
preserves the authored `root_motion` rotation: the body curves are relative to
it, and stripping it puts the model on its side. When the pass finishes it
writes each edited DMX over the path its `.vnmclip` names, then invokes the
CSDK13 `resourcecompiler` for the whole set in one batch. The compiled
`.vnmskel_c` stays beside the clips in the CSDK game addon so ModelDoc's clip
preview can resolve the tail tracks; it is deliberately excluded from the packed
VPK. The model's own skeleton already has the appended tail bones, so the
shipped addon contains only the model and clips. The working 03:50 clip is
pinned by `tools/tail_vnmclip_gate.py` and `python tools/project.py gate`.

### One clip list per hero

Importing a hero clears the previous hero's clip rows and rescans the folders
beside the new body. Each row records its `source_hero`, so the clip panel and the
tail all-write cannot mix Shiv and Werewolf actions. The AnimGraph selector shows
the graph chosen, not its complement.

### Components: the model's render list, not its filename

**Components → Find components** reads the current model's vmdl
`RenderMeshFile` list, so it works the same for a hero, an NPC, a minion or a
WIP body. The primary body and every LOD are left out of the component list; the
remaining render meshes are listed with their relative paths. This is what finds
a non-hero model whose parts are named `unnamed_1` or `ratking_minion` instead of
`gun` or `hat`. If the model has no readable vmdl, the old filename-word scan is
still used as a fallback. The page follows the imported body's vmdl even when the
saved extraction field still names the previous hero.

### Importing heroes with names S2V did not standardise

The body is chosen by a body token (`body`, `body8`, `bodyN`, `body_lodN`,
`model`, `hull`), not by file size. Familiar's head is larger than its body and
the old fallback opened the head; the importer now repairs that choice from the
hero folder. Clips, animation and anims folders are excluded from the body
fallback. Head, eyes, glasses, weapons and other real parts are companions, while
UI, closed-eye, no-shirt, no-sim and proxy variants are not imported as separate
copies. Companion imports restore the body's bind pose, action and NLA state;
Drifter's leftover sampled pose was what made its evaluated body look wider and
rotated while its mesh data was upright.

## Continuous integration and releases

`.github/workflows/ci.yml` runs on every branch push, every pull request,
and every version tag. The test job runs the unit tests, builds the addon zip,
and uploads the zip as a workflow artifact on Windows with Python 3.13. The
pages job builds the pinned family page writer in `tools/page_writer` (the
verbatim `src/page.rs` from `alacripose/orchestration-devkit` at the commit in
`tools/page_writer/PIN.json`), writes `landing/index.pins.json` from
`forge/page_content.py`, and runs `page --check` and `page --audit` on
`landing/index.html`, `landing/build.html`, `landing/status.html` and
`landing/faq.html`. A hand-edited page fails as `page-not-generated`.

A push to `main` also runs the release job after the test and pages jobs. The
job reads the version from the built zip name, creates the tag `v<version>` on
that main commit when the tag is absent, and creates or updates the release with
`hero_retarget_workbench-<version>.zip` attached. A rerun replaces the asset. If
the tag for the zip version already points at another commit, the job refuses
until `bl_info["version"]` is bumped. A merged branch no longer misses its
release because no tag push is needed.

```bash
python tools/build_pages.py --writer path/to/devkit-example --check --audit
```

## Workflow

1. **Detect Live Build** — uses the paths from Setup and lists every hero
   declared by the live build through S2V. On build 6861 this is 67 entries
   across `heroes_staging` and `heroes_wip`; 63 have body models. Four
   in-development entries declare a model path that is not in the build. S2V
   runs in a background thread.
2. **Extract Hero** — runs S2V on the selected hero and inventories the
   extraction. S2V's `-d` output includes the source `haze.vmdl` and the model
   clips. If a particular extraction has no vmdl, select the one from your S2V
   extraction with **Choose vmdl**; it is copied untouched, never synthesized.
3. **Import Hero Skeleton** — imports the live body DMX with PulseSrcOps.
4. **Import Custom Model** — glTF, GLB, FBX, OBJ, or DMX.
5. **Fit to Hero** — optional axis transform and uniform/height scale. Weights
   are never multiplied by the axis matrix.
6. **Scan Bone Map** — exact names, declared aliases and normalized names are
   matched. Every unmatched weighted group is a row: choose a target, mark it
   extra, or ignore it. The addon does not guess a nearest bone.
7. **Skeleton** — rename a custom bone and its matching vertex group, align a
   rest bone to the hero bone, align all mapped bones, copy the hero pose, or
   nudge the active pose bone. Renames refuse an occupied name before changing
   either the rig or the group.
8. **Compare** — splits the viewport and creates local views: hero body on the
   left, custom mesh on the right, both driven by the target rig when bound. A
   preview action can be applied to both rigs.
9. **Solve & Bind** — `MAPPED` is the strict default: each painted custom group
   writes only its mapped hero bone, and an unweighted vertex gets the nearest
   mapped bone family; no hero-surface sample is read. `HYBRID` samples the hero
   surface but can only add the vertex's own mapped bone, its parent or its
   direct children. `CUSTOM` and `ENVELOPE` are separate methods. Extra bones can
   be folded, kept as new hero-rig bones, or dropped. The solve is chunked on a
   timer, not one blocking `DATA_TRANSFER`.
   When a custom model's own weights are better than any solve, **Use mapped
   names** renames its mapped bones and vertex groups to the hero names and
   rebinds the original groups to the custom armature; no weight is written.
   **Bake hero to custom** does that rename automatically, then bakes every
   imported hero clip onto the custom armature and writes a custom skeleton and
   `vnmskel` under the bake folder. Import the clips on Animations first.
   To inspect hands before writing anything, use **Hand animation preview** on
   Skeleton: choose an action, play or scrub it, and nudge the selected hand or
   finger row. Hand and finger bake channels keep the custom joint positions and
   take only the hero rotation, so small rest-position differences do not pull
   the fingers apart. Stop restores the actions, pose and frame range; no keys
   are written.
10. **Mint Axis Proof** — records the weight artifact with BLAKE3, the claim,
    origin, evidence, tick span, world digest, presenter, ticket and named checks
    (coverage, normalization, influence limit, bone map, binding, extra bones,
    deformation). Export refuses a stale, unchecked or refused proof.
11. **Parts & Materials**: a custom import creates a collection for its
    objects. Choose that collection (or the active collection), press **Scan
    parts**, select a row and press **Use part**. Choose the **Source** object
    (usually the hero body), press **Scan slots**, then select one source slot
    and one part slot. **Assign selected material** replaces that part slot;
    **Append as new slot** adds one; **Clear selected slot** removes one and
    remaps face indices. There is no all-slot material copy. Fit, weights,
    materials, and export read the active part; the panel never substitutes the
    largest imported mesh.
    The material root is a content root: it must contain the
    `models/**/materials/*.vmat` tree and the texture images those materials
    reference. Staging preserves relative paths and copies only material
    assets, not notes, JSON, model clips, or arbitrary files.
12. **Export & stage** (CSDK Addon panel) — joins the collection and exports a
    Source 2 DMX on the main thread, because PulseSrcOps is an operator, then
    copies the vmdl, model clips, the replacement DMX and the material tree into
    `content/citadel_addons/<addon>` in a **background job**. The vmdl hash is
    checked after staging; `stage.json` records material and texture counts.
13. **Compile** — runs `resourcecompiler` in a background thread.
    Export & stage installs the addon at `content/citadel_addons/<addon>` in
    the CSDK13 root named by **Install root** (blank uses the CSDK13 root from
    Setup), so the addon can be opened in the CSDK itself. Compile then runs
    `resourcecompiler.exe -nop4 -f -game <CSDK game/citadel> -i
    citadel_addons/<addon>/<vmdl>` in place and leaves the compiled `_c` files
    (`.vmdl_c`, `.vmat_c`, `.vtex_c`, ...) in `game/citadel_addons/<addon>`,
    the folder modeldoc opens and a VPK is packed from. Nothing is deleted after
    the build. A failed compile keeps the prior compiled output. Staging merges
    into an existing addon folder, so files the workbench does not own survive.

## Commands

```bash
python tools/build_addon.py
blender -b --factory-startup --python tools/blender_workbench_probe.py -- --report artifacts/receipts/hero-retarget-workbench-workbench.json
blender -b --factory-startup --python tools/blender_zip_probe.py -- --zip dist/hero_retarget_workbench-0.2.8.zip --report artifacts/receipts/hero-retarget-workbench-zip.json
python tools/project.py doctor
python tools/project.py heroes
python tools/project.py extract --hero haze --out artifacts/extractions/haze
python tools/project.py stage --help
python tools/project.py compile --help
python tools/project.py update-addon --help
python tools/project.py gate
python tools/project.py status
python tools/project.py selftest
```

`stage` needs the real S2V vmdl, the target DMX, and the replacement DMX:

```bash
python tools/project.py stage \
  --extraction artifacts/extractions/haze \
  --vmdl artifacts/extractions/haze/haze.vmdl \
  --target-dmx artifacts/extractions/haze/haze_body.dmx \
  --custom-dmx artifacts/custom/haze_body.dmx \
  --target-dmx-relative models/heroes_staging/haze/haze_body.dmx \
  --vmdl-relative models/heroes_staging/haze/haze.vmdl \
  --materials-root artifacts/haze-materials \
  --addon haze_port \
  --out artifacts/staged/haze_port
```

The output is `artifacts/staged/<addon>/content/citadel_addons/<addon>/`. The
vmdl there is byte-identical to the input. `stage.json` records both hashes and
`vmdl_modified: false`. Stage copies the rest of the S2V extraction (clips,
skin, and any assets the material roots do not cover) because the vmdl
references those files; the target DMX is the only model file replaced.

`--materials-root` and `--custom-materials-root` take a **content root**, not a
loose folder of vmat files: the relative path below that root is preserved. A
hero root typically looks like
`models/heroes_staging/haze/materials/*.vmat` plus its `.png`/`.tga` textures.
Only `.vmat`/`.vmat_c`, texture images, and `.vtex` assets are staged from that
root; unrelated files are ignored. Leave `--materials-root` empty to use the
hero extraction's material tree. Custom roots are overlaid after the hero
materials, so their paths win.

## Hard boundaries

- **No KV3 parser.** The live vmdl carries its own source data and attachments.
- **No vmdl reconstruction or metadata extraction.** A vmdl emitted by S2V (or
  supplied from the user's S2V extraction) is opaque input.
- **No CSDK13 hero files as source.** The CSDK is a compiler install, not the
  hero model source.
- **No custom interchange format.** The handoff is the real S2V vmdl, a
  replacement DMX, and copied `.vmat` files.
- **No `DATA_TRANSFER` retarget path.** The solver uses mapped custom weights,
  a hero-body KD-tree sample and mapped bone envelopes; the old modifier path is
  gone.
- **No legacy digest fallback.** New proof and stage identities are BLAKE3;
  SHA-256 is retained only where it is evidence from an older stage manifest.

## Observed evidence

- Live build 6861; the roster is augmented from `heroes.vdata` and the VPK model
  listing, yielding 108 character entries after duplicate paths and props are
  removed. The picker includes Werewolf Transform, Familiar WIP and its base,
  Calico/Nano, Ratking minions, troopers, bosses and NPCs; it is not a
  staging-only or hand-maintained roster.
- WIP `heroes_wip` extraction: Abrams/Atlas emitted a 476,026-byte vmdl and 534
  DMX files.
- S2V extracted Haze into 458 DMX clips, 197 `.vnmclip` files, and a 269,939-byte
  source `haze.vmdl`.
- Real Haze body DMX imported headlessly: 120 bones, 33,366 vertices, 4
  materials.
- Addon registered and unregistered headlessly in Blender 5.4.0 Alpha; the
  export/stage probe copied the byte-marker vmdl unchanged and wrote a 30,553-byte
  replacement DMX.
- Staged Haze with 84 live material files and the full extraction; the vmdl
  SHA-256 was unchanged: `c54a0f0bede66c8a06eaa75eb5a4abde1ba4dadb80c7e6112bfc5d7b63d237a3`.
- CSDK13 compiled the staged vmdl: return code 0, 1 compiled, 0 failed, 3
  missing-material warnings; output 3,385,281-byte `.vmdl_c` at
  `artifacts/stage-final/compiled/haze_final/models/heroes_staging/haze/haze.vmdl_c`.
  The warnings are the same external dependency: `hazev2_headsmoke.vmat`
  references `models/npc/ghosts_passive/materials/gradient_trans.png`, which is
  not in the Haze extraction. The compiler still produced the model.
- 25 tests pass; `gate` passes all four structural checks (unit tests,
  compileall, no parser, no vmdl writes).

The compile was a pipeline probe using a cube as the replacement body. It proves
CSDK13 accepts the staged live vmdl and emits a compiled model; it is not a
finished custom character.

## 2026-11-12 — real-skinned-mesh supersession

**This supersedes the cube-only compile above for the end-to-end claim.** No
separate custom character mesh was present in the environment, so the probe used
the extracted Haze body DMX itself as the replacement mesh: a real skinned,
multi-material body, not a generated placeholder.

`tools/blender_real_probe.py` drove the addon through the active pipeline and
re-imported the exported DMX to measure what actually left Blender:

| Measurement | Source body | Exported DMX |
|---|---:|---:|
| Vertices | 33,366 | 33,366 |
| Bones | 120 | 120 |
| Vertex groups | 67 | 67 |
| Weighted vertices | 33,366 | 33,366 |
| Weight links | 53,834 | 53,834 |
| Material slots | 4 | 4 |
| Polygons | 59,203 | 59,203 |

All 67 vertex groups mapped by name; `unmatched` was empty. The four material
slots and their polygon assignment survived: slot 0 10,988, slot 1 8,136, slot
2 37,425, slot 3 2,654. Fit was identity. The source and exported weight sums
agree within 1e-5, and every vertex is weighted.

The exported replacement DMX is 10,430,338 bytes
(`8409a69154f4273cc899f544589fa45c94d184bd95cbfa6ff546fd76c6180a73`).
The staged vmdl remained byte-identical to the S2V extraction at
`c54a0f0bede66c8a06eaa75eb5a4abde1ba4dadb80c7e6112bfc5d7b63d237a3`,
with 654 extraction files and 84 material files. `resourcecompiler` returned
**0**: **1 compiled, 0 failed**, **5 warnings** (the real body adds the `body`
LOD to the four `body_lod1`..`body_lod3` warnings; all five are the same external
smoke-material texture). The output is
`artifacts/stage-real/compiled/haze_real/models/heroes_staging/haze/haze.vmdl_c`,
4,320,714 bytes,
`098b576fd382c6dccbb00d81f7f3327e3f0060cdc7fc1866b97c3958fbe07d60`.
The receipt is `artifacts/receipts/hero-retarget-workbench-real-parts.json`.

What this proves: the replacement mesh path preserves geometry, skeleton, vertex
groups, weights, material slots and polygon material assignment through a real
Source 2 DMX export and a real CSDK13 compile. What it does not prove: a
different custom character's bind-pose retarget. That remains the next real-mesh
unit.

## 2026-11-12 — manual workbench and Axis proof

The one-click queue was replaced by seven native subpanels: Setup, Source, Parts
& Materials, Compare, Skeleton, Weights & Proof, and Compiler Handoff. The proof
gate is BLAKE3 and the built addon carries the vendored `blake3` extension;
there is no SHA-256 fallback for new proof identity.

- 60 unit tests pass. `gate` passes all five checks; `selftest` rejects the
  planted KV3 parser.
- `blender_workbench_probe.py` passes: bone scan/rename/alignment, `FOLD` and
  `KEEP` extras, chunked weight solve, background job value, BLAKE3 proof
  `current`, changed bytes refused, export refused with `axis-proof-refused`.
  Report: `artifacts/receipts/hero-retarget-workbench-workbench.json`.
- The real Haze body probe passes with `CUSTOM` weights: 33,366 vertices, 120
  bones, 67 groups, 53,834 links and 4 materials survive the export; all seven
  comparisons match; vmdl unchanged. Proof digest
  `blake3:56ab5000287956d82687b0a0301f3402a2dcb580431b3a95fdaec6a26c5cfba8`.
  This run skipped compilation; the earlier real compile receipt remains
  separately recorded.
- The LOD/material probe passes: 3 LODs at 36,429 / 24,286 / 12,142 polygons,
  the custom `pbr.vfx` material survives on every LOD, and the vmdl is
  unchanged. Proof digest
  `blake3:d2bb9808ed071e4389f2c82fcdd31f3665f7e2f84b5724c7f7bd498863a78f81`.
- The real Haze stage now reports 84 material assets (70 textures) and 651
  extraction files; the material root is a closed `.vmat`/texture inventory,
  so notes and JSON are not staged.
- The real CSDK13 compile copied 36 compiled files back under
  `artifacts/stage-real/compiled/haze_real`: 1 `.vmdl_c`, 6 `.vmat_c`, 29
  `.vtex_c`. Both `dmf_build_*` temporary folders were removed from CSDK
  `content` and `game`; a failed compile leaves the previous output alone.
- The extracted-zip probe passes: 30 files, 8 panels, 41 operator classes,
  50 UI icons validated; `blake3` loads from the zip, not the checkout. The probe
  saves a `.blend` with the three Setup paths, reopens it, and reads the same
  values. Build: 273,938 bytes, SHA-256
  `373358426e60aec5098a5128fd149a104b82930ae40e9d299538a033aafee85c`,
  BLAKE3 `d43c924c9d1c7440895b87a809579450085a247b9e32eed5951114fb22b0ca0b`.
- `blender_probe.py` scans a two-part collection, selects each active part,
  appends every hero slot, replaces one selected slot, clears one slot and
  appends it back, then stages the DMX. The exported active part retains the
  expected material slots.
- `blender_panel_gui_probe.py` opened a real Blender window, invoked
  `dmf.compare_split`, called all seven subpanels, and saved
  `artifacts/receipts/compare-panel.png`. `blender_parts_gui_probe.py` opened
  the Parts & Materials panel with three parts and three source slots at sidebar
  width and saved `artifacts/receipts/parts-panel.png`.
  The Compare panel was blank because `SPLITSCREEN` was not a Blender 5.4
  icon; `SMOOTH` and `NORMALIZE` had the same
  defect in Weights & Proof. All three now use valid icons.
- `impeccable detect` returned `[]` for the UI source.

Not yet witnessed by the owner: the split viewport and panel layout in the
installed build. The agent recorded a real-window probe and screenshot, but the
owner still needs to inspect it. A real custom furry/huge-asset fixture and
timer chunks under a live event loop are also open. PulseSrcOps warns that a few
decimated LOD vertices exceed four weight links; the base solve is capped at four
and this warning is in the LOD decimation/export path.

## 2026-11-13 — Import and update an old addon

The **Update old addon** subpanel accepts an old addon VPK or extracted content
folder. It extracts the old package with Source 2 Viewer (a folder is used in
place), extracts the selected live hero, and uses the live model as the base.
The old cloth/physics sections are discovered from the old model by class name
and transplanted exactly, so whatever the old mod uses (for example `Softbody`,
`ClothChain`, `ClothChainHinge`, `PhysicsJointConical`, or another cloth/joint
section) survives without being rebuilt. The `Update old addon` panel reports
the section hashes and cloth-chain counts; the output `stage.json` records them
too.

The old model is kept under the default **Preserve custom only** policy when its
render-mesh paths or DMX bytes differ from the live model. Choose **Always old**
to force it or **Always live** to use the live meshes while still preserving the
cloth/physics sections. Old `.vmat`, texture and `.vtex` assets overlay the live
extraction with relative paths intact; old model, physics and skeleton files are
copied beside the preserved meshes. The job runs off Blender's main thread and
then fills the existing Source/Handoff fields, so the preserved old model and
material root are ready for the normal workbench review and compile flow.

```bash
python tools/project.py update-addon \
  --source path/to/old_addon.vpk \
  --hero doorman \
  --out artifacts/updates/doorman_updated \
  --addon doorman_updated \
  --model auto --compile
```

Use `--new-extraction` and `--new-vmdl` to reuse an existing live S2V extraction
instead of extracting the hero again. `--old-vmdl` selects one old model when a
package contains several; it may be an absolute path or a path relative to the
old package. `--no-materials` keeps only the live materials; `--preserve-section`
overrides the automatic cloth/physics section discovery with explicit names. The
migration is the one deliberate vmdl-writing path: it copies the old sections
verbatim and records their old/output SHA-256 hashes. It does not add a KV3
parser or reconstruct cloth from inferred fields.

Real Mayu migration on 2026-11-13: the old source addon produced a 343 MB stage
with 2 cloth chains, 9 hinges, 18 physics joints, 23 old model files, 111 old
material assets and 89 textures; the old cloth/physics hashes matched their
output hashes. After the owner restored CSDK13, the real compiler returned 0:
1 compiled, 0 failed, 42 compiled files, 21 reduced-CSDK material warnings. The
compiled `doorman.vmdl_c` is 5,470,101 bytes. A control compile with the
`Softbody` block removed produced a different 5,459,202-byte `.vmdl_c`, proving
the compiler retained the cloth data rather than ignoring the transplanted
section. The compiled tree is installed at
`Reduced_CSDK_13/game/citadel_addons/mayu_updated` and the source tree at
`Reduced_CSDK_13/content/citadel_addons/mayu_updated`. An agent-run retail
launch on 2026-11-13 mounted the packed VPK and rendered the Mayu model with
the dangling key/cloth moving in Sandbox; rear-view captures are in
`artifacts/mayu-launch/`. The current run still emits 50
`g_tAltColor_Reveal` texture warnings from the old source material paths; the
old compiled addon was not run side by side, so the warning is not proven
inherited. The old reveal clip is absent. Owner visual acceptance is still
pending. See `TICKET-0009`.
