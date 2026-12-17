"""Exercise the same CLI entry points under simulated network restrictions."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import urllib.error

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/roblox-ui-packs/scripts"))
import packs
import styles


def invoke(module, *args):
    out, err = io.StringIO(), io.StringIO()
    with patch.object(sys, "argv", [module.__name__, *map(str, args)]), redirect_stdout(out), redirect_stderr(err):
        status = packs.run_cli(module.main)
    return status, json.loads(out.getvalue()), err.getvalue()


@unittest.skipUnless(packs.BUNDLE.exists(), "the skill no longer ships the bundled pack snapshot")
class BundleTests(unittest.TestCase):
    def test_denied_terminal_keeps_choice_local(self):
        with tempfile.TemporaryDirectory() as tmp, patch("urllib.request.build_opener") as opener:
            opener.return_value.open.side_effect = urllib.error.URLError("DNS unavailable")
            gallery = Path(tmp) / "styles"
            status, result, msg = invoke(styles, "shop", "--game", "Steal An Egg", "--out", gallery)
            self.assertEqual(status, 0)
            self.assertIn("DNS unavailable", msg)
            self.assertTrue(result["bundled"])
            first = result["choices"][0]
            self.assertIn(first["url"], (gallery / "index.html").read_text())
            self.assertIsNone(first["image"])
            folder = Path(tmp) / "source"
            status, chosen, _ = invoke(packs, "--choices", gallery / "choices.json", "--pick", 1, "--out", folder)
            self.assertEqual(status, 0)
            self.assertTrue(chosen["bundled"])
            self.assertEqual(chosen["sha256"], first["sha256"])
            self.assertEqual(json.loads((folder / "pack.json").read_bytes())["slug"], first["slug"])
            self.assertTrue((folder / "layout.json").is_file())
            self.assertFalse((folder / "preview.png").exists())
            opener.return_value.open.assert_called_once()

    def test_no_network_and_missing_selection(self):
        with tempfile.TemporaryDirectory() as tmp, patch("urllib.request.build_opener") as opener:
            folder = Path(tmp) / "gallery"
            invoke(styles, "shop", "--bundled", "--out", folder)
            path = folder / "choices.json"
            options = json.loads(path.read_bytes())
            options[0]["sha256"] = "f" * 64
            path.write_text(json.dumps(options))
            with self.assertRaisesRegex(SystemExit, "changed or is unavailable"):
                invoke(packs, "--choices", path, "--pick", 1, "--out", folder / "pack")
            opener.assert_not_called()

    def test_http_errors_and_real_missing_pack(self):
        with patch("urllib.request.build_opener") as opener:
            for status in (403, 429, 502):
                opener.return_value.open.side_effect = urllib.error.HTTPError("url", status, "blocked", {}, None)
                code, games, msg = invoke(packs, "--list")
                self.assertEqual(code, 0)
                self.assertGreater(len(games["games"]), 0)
                self.assertIn(str(status), msg)
            opener.return_value.open.side_effect = urllib.error.HTTPError("url", 404, "missing", {}, None)
            code, result, msg = invoke(packs, "10776408857")
            self.assertEqual(code, 3)
            self.assertEqual(result["status"], "no_pack")
            self.assertEqual(msg, "")
