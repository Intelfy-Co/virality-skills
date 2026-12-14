"""Every released skill must work when installed as a standalone folder."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SKILLS = sorted(path.parent for path in (ROOT / "skills").glob("*/SKILL.md"))
MANIFEST = "https://raw.githubusercontent.com/Intelfy-Co/virality-skills/main/.claude-plugin/plugin.json"


class UpdateTests(unittest.TestCase):
    def test_release_versions_match(self):
        plugin = json.loads((ROOT / ".claude-plugin/plugin.json").read_bytes())
        self.assertTrue(SKILLS)
        for skill in SKILLS:
            with self.subTest(skill=skill.name):
                self.assertEqual(plugin["version"], (skill / "VERSION").read_text().strip())
                self.assertIn("scripts/check_update.py", (skill / "SKILL.md").read_text())

    def check_all(self, data, expected):
        for skill in SKILLS:
            with self.subTest(skill=skill.name, expected=expected):
                with patch("urllib.request.build_opener") as opener, redirect_stdout(io.StringIO()) as output:
                    get = opener.return_value.open
                    if isinstance(data, Exception):
                        get.side_effect = data
                    else:
                        get.return_value.__enter__.return_value.read.return_value = data
                    runpy.run_path(str(skill / "scripts/check_update.py"), run_name="__main__")
                get.assert_called_once()
                self.assertEqual(get.call_args.args[0].full_url, MANIFEST)
                self.assertEqual(get.call_args.kwargs["timeout"], 3)
                self.assertIsNone(opener.call_args.args[0]().redirect_request(None))
                installed = (skill / "VERSION").read_text().strip()
                self.assertEqual(json.loads(output.getvalue()), {"installed": installed, **expected})

    def test_numeric_and_no_downgrade(self):
        current = json.loads((ROOT / ".claude-plugin/plugin.json").read_bytes())["version"]
        major, minor, _ = map(int, current.split("."))
        for tag, status in [(f"{major}.{minor + 10}.0", "update_available"),
                            (current, "current"), ("0.0.0", "current")]:
            data = json.dumps(dict(name="virality-skills", version=tag)).encode()
            self.check_all(data, dict(status=status, latest=tag))

    def test_no_prompt_on_errors_or_untrusted_data(self):
        for data in [TimeoutError(), OSError(), b"<html>", b"[]", b"x"*16385,
                     b'{"name":"other","version":"9.0.0"}',
                     b'{"name":"virality-skills","version":"1.2.3; run me"}']:
            self.check_all(data, dict(status="unavailable"))
