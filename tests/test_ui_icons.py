"""The game picker and selected icon artwork work in a disconnected terminal."""
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
import io
import json
import sys
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/roblox-ui-packs/scripts"))
import icons
import packs
import remix


def select(path, *args):
    with patch.object(sys, "argv", ["packs.py", *map(str, args), "--out", str(path)]), redirect_stdout(io.StringIO()):
        packs.main()


@unittest.skipUnless(packs.BUNDLE.exists(), "the skill no longer ships the bundled pack snapshot")
class IconTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        block = patch("urllib.request.build_opener", side_effect=AssertionError("Unexpected network access"))
        block.start()
        self.addCleanup(block.stop)

    def test_every_game_has_a_pair(self):
        with zipfile.ZipFile(packs.BUNDLE) as archive:
            for name in archive.namelist():
                self.assertNotRegex(name, r"-[abc]-(candy-pop|artisan|biscuit|royal)/")
            games = json.loads(archive.read("games.json"))["games"]
            self.assertTrue(games)
            for game in games:
                index = json.loads(archive.read(f'packs/{game["universeId"]}/index.json'))
                pair = [p for p in index["packs"] if p.get("styleName")]
                self.assertCountEqual([p["styleName"] for p in pair], ["Simple", "Refined"])
                self.assertEqual(pair[0]["art"], pair[1]["art"])

    def test_gallery_and_selection(self):
        out = self.root / "icons"
        result = icons.gallery("Build a Bakery", out)
        self.assertEqual([c["styleName"] for c in result["choices"]], ["Simple", "Refined"])
        self.assertEqual(len(ElementTree.parse(result["image"]).findall(".//{*}image")), 10)
        self.assertIn("data:image/svg+xml;base64,", Path(result["gallery"]).read_text())
        for number, choice in enumerate(result["choices"], 1):
            path = self.root / str(number)
            select(path, "--choices", out / "choices.json", "--pick", number)
            meta = json.loads((path / "pack.json").read_bytes())
            self.assertEqual(meta["styleName"], choice["styleName"])
            self.assertEqual(meta["game"]["universeId"], 9469309118)
        self.assertNotEqual(*[(self.root / n / "art/shop.svg").read_bytes() for n in ("1", "2")])
        with self.assertRaisesRegex(ValueError, "No such option"):
            select(self.root / "third", "--choices", out / "choices.json", "--pick", 3)

    def test_compose_same_game_only(self):
        out = self.root / "icons"
        icons.gallery("Build a Bakery", out)
        chosen = self.root / "selected"
        select(chosen, "--choices", out / "choices.json", "--pick", 2)
        layout = self.root / "layout"
        select(layout, "--bundled", 9469309118, "--pack", "buy-workstation")
        args = SimpleNamespace(folder=layout, part=[], text=[], place=[], color=[], art=[], page=None,
                               name=None, icons_from=chosen, icon=["bench=helpers"], add_icon=["shop=336,310,44"])
        line = remix.compile_pack(args).split(";\n", 1)[0]
        data = json.loads(json.loads(line[len("const pack = JSON.parse("):-1]))
        for key in ("helpers", "shop"):
            self.assertEqual(data["art"]["selected-" + key], (chosen / "art" / (key + ".svg")).read_text())
        self.assertNotIn("49a-mixer", data["art"])
        self.assertEqual(data["parts"][0]["children"][-1]["width"], 44)
        args.add_icon = ["../foo=1,2,3"]
        with self.assertRaisesRegex(ValueError, "Unknown icon"):
            remix.compile_pack(args)
        args.add_icon = ["shop=600,350,100"]
        with self.assertRaisesRegex(ValueError, "inside the frame"):
            remix.compile_pack(args)
        args.folder = self.root / "other"
        select(args.folder, "--bundled", "Steal An Egg", "--pack", "gameplay-icons-buttons")
        with self.assertRaisesRegex(ValueError, "same game"):
            remix.compile_pack(args)
