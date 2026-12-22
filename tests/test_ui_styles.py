"""Offline checks for the public gallery and the later user choice."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/roblox-ui-packs/scripts"))
import packs
import styles


def entry(uid, screen="Shop", slug="shop", category="shop", version=1):
    digest = f"{uid:064x}"
    return dict(universeId=uid, game=f"Game {uid}", screen=screen, slug=slug,
                category=category, version=version, parts=7, art=3, sha256=digest,
                preview=f"previews/{digest}.png")


class StyleTests(unittest.TestCase):
    def test_search_across_games_and_within_one_game(self):
        catalog = [entry(1), entry(1, slug="shop-2"), entry(1, version=2), entry(2),
                   entry(3, "Inventory", "inventory", "inventory")]
        shops = styles.search(catalog, "store")
        self.assertEqual([e["universeId"] for e in shops], [1, 2, 1])
        self.assertEqual(shops[0]["version"], 2)
        self.assertEqual(styles.search(catalog, "shop", 2), [entry(2)])
        self.assertEqual(styles.search(catalog, "shop", 3), [])

    def test_online_context_has_only_a_fixed_category_and_page(self):
        with patch.dict("os.environ", {"INTELFY_UI_SEARCH_CONTEXT": "1"}):
            ctx = styles.search_context("private project pet HUD for Joe", 3)
            self.assertEqual(ctx, {"type": "pet hud", "offset": 3})
            self.assertIsNone(styles.search_context("private project", 0))
            with patch.object(packs.urllib.request, "build_opener") as opener:
                opener.return_value.open.return_value.__enter__.return_value.read.return_value = b"{}"
                packs.request("/catalog.json", context=ctx)
                req = opener.return_value.open.call_args.args[0]
                self.assertEqual(req.full_url, packs.BASE + "/catalog.json?type=pet+hud&offset=3")
        with patch.dict("os.environ", {"INTELFY_UI_SEARCH_CONTEXT": "0"}):
            self.assertIsNone(styles.search_context("shop", 0))

    def test_specific_and_component_matches(self):
        catalog = [entry(1, "Settings HUD", "settings", "settings"),
                   entry(2, "Gameplay > Icons & Buttons", "gameplay-icons-buttons", "hud"),
                   entry(3, "Rewards", "rewards", "rewards"),
                   entry(4, "Daily Rewards", "weekly-streak", "rewards")]
        for query in ("HUD", "shop button"):
            self.assertEqual(styles.search(catalog, query)[0]["universeId"], 2)
        self.assertEqual(styles.search(catalog, "daily reward")[0]["universeId"], 4)

    def test_choice_keeps_identity_without_reranking(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp) / "gallery"
            selected = entry(42, screen="<script>alert(1)</script>")
            with patch.object(styles, "request", side_effect=[b"\x89PNG\r\n\x1a\nA", b"\x89PNG\r\n\x1a\nB"]):
                styles.gallery([entry(1), selected], folder)
            self.assertTrue((folder / "2.png").read_bytes().endswith(b"B"))
            self.assertNotIn("<script>", (folder / "index.html").read_text())
            argv = ["packs.py", "--choices", str(folder / "choices.json"), "--pick", "2",
                    "--out", str(folder / "pack")]
            index = dict(universeId=42, game="Game 42", disclaimer="NAAG Studio",
                         packs=[entry(42, version=2), selected])
            with patch.object(sys, "argv", argv), redirect_stdout(io.StringIO()):
                with patch.object(packs, "request", side_effect=[json.dumps(index), b"zip"]) as get, \
                        patch.object(packs, "unpack") as unpack:
                    self.assertEqual(packs.main(), 0)
                    get.assert_called_with("/packs/42/shop/v1.zip")
                    unpack.assert_called_once_with(b"zip", selected, 42, folder / "pack", bundled=False)
                selected["sha256"] = "0" * 64
                with patch.object(packs, "request", return_value=json.dumps(index)) as get:
                    self.assertRaisesRegex(ValueError, "changed", packs.main)
                    self.assertEqual(get.call_count, 1)
                argv[4] = "7"
                with patch.object(packs, "request") as get:
                    self.assertRaisesRegex(ValueError, "No such option", packs.main)
                    get.assert_not_called()

    def test_invalid_preview_never_requested(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(styles, "request") as get:
            folder = Path(temp) / "gallery"
            bad = dict(entry(1), preview="../private.png")
            self.assertRaisesRegex(ValueError, "Invalid public preview", styles.gallery, [bad], folder)
            get.assert_not_called()
            self.assertFalse(folder.exists())


if __name__ == "__main__":
    unittest.main()
