import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PageWriterPinTests(unittest.TestCase):
    def test_page_module_matches_the_pin(self):
        pin = json.loads((ROOT / "tools" / "page_writer" / "PIN.json").read_text(encoding="utf-8"))
        source = (ROOT / "tools" / "page_writer" / "src" / "page.rs").read_bytes()
        # A Windows checkout may expand LF to CRLF; the pin names the source bytes with LF.
        normalized = source.replace(b"\r\n", b"\n")
        self.assertEqual(hashlib.sha256(normalized).hexdigest(), pin["sha256_lf"])
        self.assertEqual(len(normalized.decode("utf-8").splitlines()), pin["lines"])
        self.assertEqual(pin["repository"], "https://github.com/alacripose/orchestration-devkit")


if __name__ == "__main__":
    unittest.main()
