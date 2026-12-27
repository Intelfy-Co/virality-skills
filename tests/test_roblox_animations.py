"""Offline checks, no production requests, credentials or Roblox uploads."""
import hashlib, io, json, os, sys, tempfile, unittest, urllib.error, urllib.parse
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/roblox-animations/scripts"))
import animations, upload_animation

MODEL, RIG, PREVIEW = b"<roblox!" + b"m" * 20, b"<roblox!" + b"r" * 20, b"RIFF\0\0\0\0WEBPdata"


def row(name="horse_gallop", rig="Horse"):
    asset = lambda kind, data, filename: {"url": f"{animations.PREFIX}/animations/{name}/files/{kind}", "filename": filename,
                                          "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
    assets = {"model": asset("model", MODEL, name + ".rbxm"), "preview": asset("preview", PREVIEW, name + ".webp")}
    if rig not in ("R6", "R15"):
        assets["rig"] = asset("rig", RIG, ("Beast" if rig == "Creature" else rig) + ".rbxm")
    return {"id": name, "name": "Horse gallop", "rig": rig, "seconds": 0.5, "loop": True, "markers": [], "page": "https://naagstudio.com/animations/#horse-gallop", "assets": assets}


def serve(path, *_args, **_kw):
    return {"model": MODEL, "rig": RIG, "preview": PREVIEW}[path.rsplit("/", 1)[1]]


class AnimationSkillTest(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.out = Path(t.name)

    def test_fetch_brings_the_rig_and_reuses_the_cache(self):
        for name, rig, expected in [("horse_gallop", "Horse", {"model", "rig"}), ("creature_idle", "Creature", {"model", "rig"}), ("r15_sprint", "R15", {"model"})]:
            with self.subTest(name), patch.object(animations, "detail", return_value=row(name, rig)), patch.object(animations, "request", side_effect=serve) as req:
                _, files = animations.fetch(name, self.out / name)
                self.assertEqual(set(files), expected)
                animations.fetch(name, self.out / name)
                self.assertEqual(req.call_count, len(expected))
        with patch.object(animations, "detail", return_value=row("r15_sprint", "R15")):
            with self.assertRaisesRegex(ValueError, "has no rig"):
                animations.fetch("r15_sprint", self.out, ["rig"])

    def test_unexpected_files_are_refused(self):
        with patch.object(animations, "detail", return_value=row()), patch.object(animations, "request", return_value=MODEL + b"."):
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                animations.fetch("horse_gallop", self.out)
        self.assertEqual(list(self.out.iterdir()), [])
        for change in ({"url": "https://example.org/x"}, {"filename": "../x.rbxm"}, {"filename": "other.rbxm"}):
            bad = row()
            bad["assets"]["model"].update(change)
            with self.subTest(change), patch.object(animations, "detail", return_value=bad), patch.object(animations, "request", side_effect=serve):
                with self.assertRaisesRegex(ValueError, "Unexpected"):
                    animations.fetch("horse_gallop", self.out)
        script = b"print('not a model')"
        bad = row()
        bad["assets"]["model"]["sha256"] = hashlib.sha256(script).hexdigest()
        with patch.object(animations, "detail", return_value=bad), patch.object(animations, "request", return_value=script):
            with self.assertRaisesRegex(ValueError, "file type"):
                animations.fetch("horse_gallop", self.out)
        with patch.object(animations, "detail", return_value=row()), patch.object(animations, "request", side_effect=serve):
            _, files = animations.fetch("horse_gallop", self.out)
            files["model"].write_bytes(b"<roblox!local edits")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                animations.fetch("horse_gallop", self.out)
        self.assertEqual(files["model"].read_bytes(), b"<roblox!local edits")

    def test_versioned_search_and_context(self):
        version = json.loads((ROOT / ".claude-plugin/plugin.json").read_text())["version"]
        for skill in (ROOT / "skills").iterdir():
            self.assertEqual((skill / "VERSION").read_text().strip(), version, skill.name)
        for toggle, query, expected in [("1", "katana slash", "sword"), ("1", "secret project name", None), ("0", "katana slash", None)]:
            with self.subTest(query=query, toggle=toggle), patch.dict(os.environ, NAAG_ANIMATION_SEARCH_CONTEXT=toggle), patch.object(animations.opener, "open") as op, \
                    redirect_stdout(io.StringIO()), patch.object(sys, "argv", ["animations.py", "search", query, "--rig", "R6", "--offset", "8"]):
                reply = op.return_value.__enter__.return_value
                reply.read.return_value, reply.status = b'{"results":[]}', 200
                animations.main()
                op.assert_called_once()
                req = op.call_args.args[0]
                self.assertEqual(req.get_header("User-agent"), "NAAG-Animations/" + version)
                self.assertEqual(req.get_header("X-naag-animation-category"), expected)
                self.assertNotIn("Authorization", req.headers)
                url = urllib.parse.urlsplit(req.full_url)
                self.assertEqual(url.netloc + url.path, "naagstudio.com/api/animations/v1/search")
                self.assertEqual(urllib.parse.parse_qs(url.query), {"q": [query], "rig": ["R6"], "limit": ["8"], "offset": ["8"]})

    def test_context_only_goes_with_searches(self):
        with patch.object(animations.opener, "open") as op:
            op.return_value.__enter__.return_value.status = 200
            op.return_value.__enter__.return_value.read.return_value = b"{}"
            animations.request(animations.PREFIX + "/facets", category="sword")
            animations.request(animations.PREFIX + "/search?q=x", category="private game title")
            for call in op.call_args_list:
                self.assertEqual(set(call.args[0].headers), {"User-agent"})

    def test_errors_are_explained_without_retrying(self):
        for code, body, headers, text in [(429, b"{}", {"Retry-After": "27"}, "Wait 27 seconds"), (400, b'{"error":"Unknown section"}', {}, "Unknown section"), (502, b"<html>", {}, "HTTP 502")]:
            error = urllib.error.HTTPError(animations.BASE, code, "x", headers, io.BytesIO(body))
            with self.subTest(code), patch.object(animations.opener, "open", side_effect=error) as op:
                with self.assertRaisesRegex(ValueError, text):
                    animations.request(animations.PREFIX + "/facets")
                op.assert_called_once()

    def test_upload_happens_once(self):
        done = {"done": True, "response": {"assetType": "Animation", "assetId": "7654321"}}
        with patch.object(animations, "detail", return_value=row()), patch.object(animations, "request", side_effect=serve), \
                patch.dict(os.environ, ROBLOX_OPEN_CLOUD_API_KEY="local-test-only"), patch.object(upload_animation, "cloud", side_effect=[{"path": "operations/test-id"}, done]) as cloud:
            for _ in range(2):
                self.assertEqual(upload_animation.publish("horse_gallop", self.out, "groupId", "123456")["animationId"], "rbxassetid://7654321")
            self.assertEqual(cloud.call_count, 2)
            body = cloud.call_args_list[0].args[1]
            for part in (b'"assetType": "Animation"', b'"groupId": "123456"', b"Content-Type: model/x-rbxm", MODEL):
                self.assertIn(part, body)

    def test_uncertain_or_unauthorised_upload_is_not_repeated(self):
        with patch.object(animations, "detail", return_value=row()), patch.object(animations, "request", side_effect=serve):
            with patch.dict(os.environ, ROBLOX_OPEN_CLOUD_API_KEY=""):
                with self.assertRaisesRegex(ValueError, "Missing"):
                    upload_animation.publish("horse_gallop", self.out, "userId", "5")
            with patch.dict(os.environ, ROBLOX_OPEN_CLOUD_API_KEY="local-test-only"), patch.object(upload_animation, "cloud", side_effect=OSError("lost connection")) as cloud:
                with self.assertRaises(OSError):
                    upload_animation.publish("horse_gallop", self.out, "userId", "5")
                with self.assertRaisesRegex(ValueError, "uncertain"):
                    upload_animation.publish("horse_gallop", self.out, "userId", "5")
                cloud.assert_called_once()

    def test_ids(self):
        for bad in ("../x", "R15 Sprint", "a", "x" * 49, "horse?y"):
            with self.assertRaises(ValueError):
                animations.detail(bad)


if __name__ == "__main__":
    unittest.main()
