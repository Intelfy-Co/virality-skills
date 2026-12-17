"""While the UI pack library is offline the skill has no local copy of the packs and says so plainly."""
from contextlib import redirect_stderr
import io
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
import urllib.error

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/roblox-ui-packs/scripts"))
import games
import icons
import packs
import styles

ROOT = Path(__file__).resolve().parents[1]
MISSING = ROOT / "skills/roblox-ui-packs/assets/does-not-exist.zip"


class UnavailableTests(unittest.TestCase):
    def test_no_pack_snapshot_is_shipped(self):
        self.assertFalse((ROOT / "skills/roblox-ui-packs/assets/public-packs.zip").exists())
        self.assertIn("skills/roblox-ui-packs/assets/public-packs.zip", (ROOT / ".gitignore").read_text())

    def test_local_lookups_report_the_library_offline(self):
        with patch.object(packs, "BUNDLE", MISSING):
            with self.assertRaises(packs.LibraryUnavailable) as caught:
                packs.bundled_request("/catalog.json")
        self.assertEqual(str(caught.exception), packs.UNAVAILABLE)

    def test_every_script_exits_with_the_notice_when_the_library_is_offline(self):
        paused = urllib.error.HTTPError(packs.BASE + "/catalog.json", 503, "Service Unavailable", {}, None)
        cases = [(packs, ["packs.py", "--list"]), (styles, ["styles.py", "shop", "--out", "x"]),
                 (games, ["games.py", "shop", "--out", "x"]), (icons, ["icons.py", "Some Game", "--out", "x"])]
        for module, argv in cases:
            with self.subTest(script=argv[0]), patch.object(packs, "BUNDLE", MISSING), \
                    patch.object(sys, "argv", argv), patch("urllib.request.OpenerDirector.open", side_effect=paused), \
                    redirect_stderr(io.StringIO()) as err:
                with self.assertRaises(SystemExit) as caught:
                    packs.run_cli(module.main)
            self.assertEqual(str(caught.exception.code), packs.UNAVAILABLE)
            self.assertNotIn("bundled public snapshot", err.getvalue())


if __name__ == "__main__":
    unittest.main()
