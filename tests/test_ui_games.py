"""Visual game choices, catalog links and the handoff to icon selection."""
from contextlib import redirect_stdout
from pathlib import Path
import io
import json
import sys
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/roblox-ui-packs/scripts"))
import games
import icons
import packs


@unittest.skipUnless(packs.BUNDLE.exists(), "the skill no longer ships the bundled pack snapshot")
class GameTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.entries = json.loads(packs.bundled_request("/catalog.json"))["packs"]
        block = patch("urllib.request.build_opener", side_effect=AssertionError("Unexpected network access"))
        block.start()
        self.addCleanup(block.stop)

    def test_shortlist_and_more(self):
        for query in ("daily rewards", "pet HUD", "shop", "UI", "nonexistent"):
            ranked, examples = games.shortlist(self.entries, query)
            self.assertEqual(examples, query in {"UI", "nonexistent"})
            self.assertGreaterEqual(len(ranked), 6)
            self.assertEqual(len(ranked), len({p["universeId"] for p in ranked}))
        first = games.gallery("shop", self.root / "first", bundled=True)
        more = games.gallery("shop", self.root / "more", offset=3, bundled=True)
        self.assertEqual(len({c["universeId"] for c in first["choices"] + more["choices"]}), 6)
        empty = games.gallery("shop", self.root / "last", offset=1000, bundled=True)
        self.assertIsNone(empty["image"])
        self.assertIn(packs.CATALOG, Path(empty["gallery"]).read_text())

    def test_network_failure_keeps_visible_assets_and_links(self):
        with patch.object(packs, "request", side_effect=packs.NetworkUnavailable) as request:
            result = games.gallery("pet HUD", self.root / "games")
            request.assert_called_once()
        self.assertIn("Pet Simulator", result["choices"][0]["game"])
        html = Path(result["gallery"]).read_text()
        svg = Path(result["image"]).read_text()
        ElementTree.fromstring(svg)
        self.assertIn('href="https://naagstudio.com/ui-library"', html)
        self.assertEqual(html.count("<article>"), 3)
        for c in result["choices"]:
            self.assertIsNone(c["image"])
            self.assertTrue(c["assets"])
            self.assertIn(c["gameUrl"], html)
            self.assertEqual(packs.resolve(c["gameUrl"], bundled=True)[0], c["universeId"])
            self.assertIn(c["previewUrl"], html)
        for content in (html, svg):
            self.assertEqual(content.count("data:image/svg+xml"), sum(len(c["assets"]) for c in result["choices"]))

    def test_online_screens_are_embedded(self):
        with patch.object(packs, "request", return_value=b"\x89PNG\r\n\x1a\n") as request:
            result = games.gallery("daily rewards", self.root / "games")
        self.assertEqual(request.call_count, 3)
        self.assertEqual([c.kwargs["context"] for c in request.call_args_list],
                         [{"type": "daily reward", "offset": 0}, None, None])
        for c, call in zip(result["choices"], request.call_args_list):
            self.assertIn("daily", c["screen"].lower())
            self.assertEqual(call.args[0], f'/previews/{c["sha256"]}.png')
        for key in ("image", "gallery"):
            self.assertEqual(Path(result[key]).read_text().count("data:image/png"), 3)

    def test_number_and_catalog_link_select_same_icons(self):
        out = self.root / "games"
        choices = games.gallery("shop", out, bundled=True,
                                games=["Steal An Egg", "Build a Bakery", "Steal An Egg"])["choices"]
        self.assertEqual(len(choices), 2)
        self.assertIn("Bakery", choices[1]["game"])
        direct = icons.gallery(choices[1]["gameUrl"], self.root / "direct")
        self.assertIn(packs.CATALOG, Path(direct["gallery"]).read_text())
        saved = out / "games.json"
        args = ["icons.py", "--games", str(saved), "--pick", "2", "--out", str(self.root / "icons")]
        with patch.object(sys, "argv", args), redirect_stdout(io.StringIO()) as buf:
            icons.main()
            self.assertEqual(json.loads(buf.getvalue())["choices"], direct["choices"])
            choices[1]["game"] = choices[0]["game"]
            saved.write_text(json.dumps(choices))
            with self.assertRaisesRegex(ValueError, "identity"):
                icons.main()
        with self.assertRaisesRegex(ValueError, packs.CATALOG):
            icons.load_styles("Not a known reference game")
