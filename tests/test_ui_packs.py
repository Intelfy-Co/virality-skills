"""Offline checks for game resolution, archive verification and selective remixing."""
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/roblox-ui-packs/scripts"))
import packs
import remix


class UiPackTests(unittest.TestCase):
    def test_lookup_is_public(self):
        with patch.object(packs.urllib.request, "build_opener") as opener:
            response = opener.return_value.open.return_value.__enter__.return_value
            response.read.return_value = b'{"games":[{"name":"Egg","universeId":11}]}'
            self.assertEqual(packs.resolve("egg"), (11, "Egg"))
            req = opener.return_value.open.call_args.args[0]
            self.assertEqual(req.full_url, "https://naagstudio.com/ui-packs/games.json")
            self.assertFalse(req.has_header("Authorization"))
            self.assertFalse(req.has_header("Cookie"))

    def test_ambiguous_game(self):
        names = ["[Winter] Egg", "[UPD] Egg"]
        data = {"games": [{"universeId": i + 1, "name": n} for i, n in enumerate(names)]}
        with patch.object(packs, "request", return_value=json.dumps(data)):
            self.assertRaisesRegex(ValueError, "No unique exact", packs.resolve, "Egg")
            self.assertEqual(packs.resolve("2"), (2, None))

    def test_game_identity(self):
        game = {"name": "[WINTER] Steal An Egg", "universeId": 11}
        sequel = {"name": "Steal An Egg 2", "universeId": 12}
        response = {"games": [sequel, game], "total": 2}
        with patch.object(packs, "request", return_value=json.dumps(response)):
            self.assertEqual(packs.resolve("steal an egg")[0], 11)
            self.assertRaisesRegex(ValueError, "No unique exact", packs.resolve, "steal")

    def test_verified_download_and_remix(self):
        meta = {"schema": 1, "game": {"universeId": 11}, "source": {"screen": "Shop"},
                "slug": "shop", "version": 1, "groups": {"buttons": ["buy"]}, "art": []}
        layout = {"type": "FRAME", "key": "main", "children": [
            {"type": "FRAME", "key": "buy", "children": [
                {"type": "TEXT", "key": "buy.label", "text": "Buy", "color": "#ff0000"}]},
            {"type": "FRAME", "key": "skip"}]}
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w") as archive:
            for name, value in [("pack", meta), ("layout", layout), ("tokens", {"accent": "#ff0000"})]:
                archive.writestr(name + ".json", json.dumps(value))
            archive.writestr("preview.png", b"preview")
        blob = stream.getvalue()
        entry = {"slug": "shop", "version": 1, "bytes": len(blob), "sha256": hashlib.sha256(blob).hexdigest()}
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "pack"
            self.assertRaisesRegex(ValueError, "SHA-256", packs.unpack, blob + b"x", entry, 11, folder)
            self.assertRaisesRegex(ValueError, "identity", packs.unpack, blob, entry, 12, folder)
            self.assertFalse(folder.exists())
            packs.unpack(blob, entry, 11, folder)
            self.assertRaisesRegex(ValueError, "already exists", packs.unpack, blob, entry, 11, folder)
            args = SimpleNamespace(folder=folder, part=["buttons"], text=["buy.label=Equip"],
                                   color=["accent=#0011ff"], art=[], place=[], page=None, name=None)
            script = remix.compile_pack(args)
            self.assertIn("Equip", script)
            self.assertIn("#0011ff", script)
            self.assertNotIn("skip", script)
            self.assertEqual(json.loads((folder / "layout.json").read_bytes()), layout)
            args.part = ["buy", "buy.label"]
            self.assertRaisesRegex(ValueError, "parent or its child", remix.compile_pack, args)

    def test_detailed_artwork_compacts_losslessly(self):
        shape = '<path d="M1 2L3 4L5 6" fill="#ffaacc" stroke="#445566"/>'
        data = json.dumps({"art": {"pattern": "<svg>" + shape * 1500 + "</svg>"}})
        script = "const pack = JSON.parse(" + json.dumps(data) + ");\nreturn pack;"
        compact = remix.compact_script(script)
        self.assertLess(len(compact), 50000)
        first, second, _ = compact.splitlines()
        fragments = json.loads(first[len("const fragments="):-1])
        compressed, _ = json.JSONDecoder().raw_decode(second[len("const pack = JSON.parse("):])
        rebuilt = "".join(fragments[ord(c) - 0xe000] if 0xe000 <= ord(c) < 0xe400 else c for c in compressed)
        self.assertEqual(rebuilt, data)


if __name__ == "__main__":
    unittest.main()
