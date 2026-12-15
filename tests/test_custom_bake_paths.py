"""Regression tests for the custom bake folder path on Windows.

The Lash report on 0.22.11 failed with WinError 3 because the full model path was
used twice as the bundle folder name. The full destination was 268 characters,
past the Windows 260-character limit. These tests pin the short model folder,
the non-repeated bundle path, the path-limit refusal that names Custom bake
folder (custom_bake_dir), the collision refusal for two picks with the same short
name, and the existing override and vnmskel pointing.
"""
from __future__ import annotations

import importlib.util
import shutil
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
ADDON = ROOT / "blender" / "hero_retarget_workbench"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

LASH_MODEL = "models/heroes_wip/lash/lash.vmdl_c"
OTHER_LASH_MODEL = "models/heroes_staging/lash/lash.vmdl_c"
DEFAULT_WORKSPACE = "/".join(["C:", "Users", "DELL", "AppData", "Roaming", "Blender Foundation", "Blender", "5.4", "datafiles", "hero_retarget_workbench"])


def _load_rigops():
    class Operator:
        pass

    class Vector:
        def __init__(self, *args):
            self.args = args

    bpy = types.ModuleType("bpy")
    bpy_types = types.ModuleType("bpy.types")
    bpy_types.Operator = Operator
    bpy.types = bpy_types
    bpy_path = types.ModuleType("bpy.path")
    bpy_path.abspath = lambda value: str(Path(value))
    bpy.path = bpy_path
    bpy.app = types.SimpleNamespace(
        handlers=types.SimpleNamespace(load_post=[]),
        timers=types.SimpleNamespace(
            register=lambda *args, **kwargs: None,
            unregister=lambda *args, **kwargs: None,
        ),
    )

    mathutils = types.ModuleType("mathutils")
    mathutils.Vector = Vector

    core = types.ModuleType("_dmf_custom_bake_test.core")
    core.project_root = lambda settings: Path(getattr(settings, "_workspace", DEFAULT_WORKSPACE))
    core.set_status = lambda *args, **kwargs: None
    core.select_only = lambda *args, **kwargs: None

    tailops = types.ModuleType("_dmf_custom_bake_test.tailops")
    tailops.export_tail_skeleton = lambda settings, path: (
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        or Path(path).write_text("dmx", encoding="utf-8")
    )
    tailops._bake_body_action = lambda *args, **kwargs: None
    tailops.apply_retarget_pose = lambda *args, **kwargs: None

    clipops = types.ModuleType("_dmf_custom_bake_test.clipops")
    clipops.write_action = lambda *args, **kwargs: None
    jobs = types.ModuleType("_dmf_custom_bake_test.jobs")
    jobs._tag_redraw = lambda: None
    parts = types.ModuleType("_dmf_custom_bake_test.parts")
    parts.export_meshes = lambda settings: ()
    proofing = types.ModuleType("_dmf_custom_bake_test.proofing")
    proofing.bump_tick = lambda settings: None

    package = types.ModuleType("_dmf_custom_bake_test")
    package.__path__ = [str(ADDON)]
    stubs = {
        "bpy": bpy,
        "bpy.types": bpy_types,
        "bpy.path": bpy_path,
        "mathutils": mathutils,
        "_dmf_custom_bake_test": package,
        "_dmf_custom_bake_test.clipops": clipops,
        "_dmf_custom_bake_test.core": core,
        "_dmf_custom_bake_test.jobs": jobs,
        "_dmf_custom_bake_test.parts": parts,
        "_dmf_custom_bake_test.proofing": proofing,
        "_dmf_custom_bake_test.tailops": tailops,
    }
    with patch.dict(sys.modules, stubs):
        spec = importlib.util.spec_from_file_location(
            "_dmf_custom_bake_test.rigops", ADDON / "rigops.py"
        )
        module = importlib.util.module_from_spec(spec)
        sys.modules["_dmf_custom_bake_test.rigops"] = module
        assert spec.loader is not None
        spec.loader.exec_module(module)
    return module


def make_settings(**overrides):
    values = {
        "_workspace": DEFAULT_WORKSPACE,
        "project_root": "",
        "custom_bake_dir": "",
        "hero_slug": LASH_MODEL,
        "target_armature": object(),
        "custom_armature": object(),
        "custom_mesh": None,
        "clip_vnmskel": "",
        "body_dmx": "",
        "extraction_dir": "",
        "clips": [],
        "job_running": False,
    }
    values.update(overrides)
    return types.SimpleNamespace(**values)


class CustomBakePathTests(unittest.TestCase):
    def setUp(self):
        self.rigops = _load_rigops()
        self.workspace = ROOT / "artifacts" / "test-custom-bake-paths"
        shutil.rmtree(self.workspace, ignore_errors=True)
        self.workspace.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        shutil.rmtree(self.workspace, ignore_errors=True)

    def test_default_workspace_lash_bake_paths_stay_under_windows_limit(self):
        settings = make_settings()
        output = self.rigops.output_folder(settings)
        with patch.object(Path, "mkdir"), patch.object(
            self.rigops.tailops, "export_tail_skeleton"
        ):
            bundle = self.rigops.export_bundle(settings, output)
        skeleton = bundle["skeleton"]
        self.assertLess(
            len(str(skeleton)),
            260,
            f"custom bake skeleton path is {len(str(skeleton))} characters: {skeleton}",
        )
        self.assertEqual(output.name, "lash")
        self.assertEqual(skeleton.name, "lash_custom_skel.dmx")
        self.assertEqual(
            skeleton.relative_to(output).as_posix(),
            "models/heroes_staging/dmx/mesh/lash_custom_skel.dmx",
        )
        self.assertNotIn("models_heroes_wip_lash_lash.vmdl_c", str(skeleton))

    def test_custom_bake_dir_override_keeps_vnmskel_pointing(self):
        chosen = self.workspace / "chosen bake"
        source = self.workspace / "source.vnmskel"
        source.write_text("m_sourceFilename = \"old_skeleton.dmx\"\n", encoding="utf-8")
        settings = make_settings(
            custom_bake_dir=str(chosen),
            clip_vnmskel=str(source),
            _workspace=str(self.workspace),
        )
        output = self.rigops.output_folder(settings)
        self.assertEqual(output, chosen)
        bundle = self.rigops.export_bundle(settings, output)
        self.assertEqual(bundle["skeleton"].name, "lash_custom_skel.dmx")
        self.assertEqual(
            bundle["skeleton"].relative_to(output).as_posix(),
            "models/heroes_staging/dmx/mesh/lash_custom_skel.dmx",
        )
        self.assertEqual(
            bundle["vnmskel"],
            output / "models" / "heroes_staging" / "lash_custom.vnmskel",
        )
        text = bundle["vnmskel"].read_text(encoding="utf-8")
        self.assertIn(
            "m_sourceFilename = \"models/heroes_staging/dmx/mesh/lash_custom_skel.dmx\"",
            text,
        )

    def test_over_limit_output_path_refuses_before_export_naming_field(self):
        settings = make_settings()
        long_output = Path("C:/" + "a" * 300)
        with patch.object(Path, "mkdir") as mkdir, patch.object(
            self.rigops.tailops, "export_tail_skeleton"
        ) as export:
            with self.assertRaises(self.rigops.RigError) as raised:
                self.rigops.export_bundle(settings, long_output)
        message = str(raised.exception)
        self.assertIn("custom-bake-path-too-long", message)
        self.assertIn("Custom bake folder", message)
        self.assertIn("custom_bake_dir", message)
        mkdir.assert_not_called()
        export.assert_not_called()

    def test_two_picks_with_same_short_name_cannot_share_default_folder(self):
        first = make_settings(hero_slug=LASH_MODEL, _workspace=str(self.workspace))
        folder = self.rigops.prepare_output_folder(first, rows=[])
        self.assertEqual(folder.name, "lash")
        self.assertEqual(self.rigops.output_folder(first), folder)
        second = make_settings(hero_slug=OTHER_LASH_MODEL, _workspace=str(self.workspace))
        with self.assertRaises(self.rigops.RigError) as raised:
            self.rigops.prepare_output_folder(second, rows=[])
        message = str(raised.exception)
        self.assertIn("custom-bake-folder-collision", message)
        self.assertIn("Custom bake folder", message)
        self.assertIn("custom_bake_dir", message)


if __name__ == "__main__":
    unittest.main()
