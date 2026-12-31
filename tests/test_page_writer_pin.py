import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PageWriterPinTests(unittest.TestCase):
    def test_writer_pin_names_door_source_and_pins_digests(self):
        pin = json.loads((ROOT / "landing" / "writer-pin.json").read_text(encoding="utf-8"))
        self.assertEqual(pin["writer"]["repo"], "alacripose/orchestration-devkit")
        self.assertTrue(pin["writer"]["source_digest"].startswith("blake3:"))
        self.assertEqual(pin["pins"]["path"], "landing/pages.pins.json")
        self.assertTrue(pin["pins"]["digest"].startswith("blake3:"))
        pins = json.loads((ROOT / pin["pins"]["path"]).read_text(encoding="utf-8"))
        self.assertIn("settings", pins)
        self.assertIn("midnight", pins["settings"]["themes"])
        for page in pins["pages"]:
            path = ROOT / "landing" / page["out"]
            self.assertTrue(path.is_file(), f"missing emitted page {path}")
            text = path.read_text(encoding="utf-8")
            self.assertIn("data-theme=", text)
            self.assertIn("theme-switch", text)


if __name__ == "__main__":
    unittest.main()
