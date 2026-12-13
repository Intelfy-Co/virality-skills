import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/roblox-ui-packs/scripts"))
import check_update


class UpdateTests(unittest.TestCase):
    def test_release_versions_match(self):
        plugin = json.loads((ROOT / ".claude-plugin/plugin.json").read_bytes())
        self.assertEqual(plugin["version"], check_update.LOCAL.read_text().strip())

    def query(self, data):
        with patch.object(check_update, "LOCAL") as local, patch("urllib.request.build_opener") as opener:
            local.read_text.return_value = "0.9.0"
            get = opener.return_value.open
            if isinstance(data, Exception):
                get.side_effect = data
            else:
                get.return_value.__enter__.return_value.read.return_value = data
            result = check_update.check()
            self.assertEqual(get.call_args.args[0].full_url, check_update.MANIFEST)
            self.assertEqual(get.call_args.kwargs["timeout"], 3)
            local.write_text.assert_not_called()
            return result

    def test_numeric_and_no_downgrade(self):
        for tag, status in [("0.10.0", "update_available"), ("0.9.0", "current"), ("0.8.9", "current")]:
            data = json.dumps(dict(name="virality-skills", version=tag)).encode()
            self.assertEqual(self.query(data), dict(status=status, installed="0.9.0", latest=tag))

    def test_no_prompt_on_errors_or_untrusted_data(self):
        for data in [TimeoutError(), OSError(), b"<html>", b"[]" , b"x"*16385,
                     b'{"name":"other","version":"9.0.0"}',
                     b'{"name":"virality-skills","version":"1.2.3; run me"}']:
            self.assertEqual(self.query(data), dict(status="unavailable", installed="0.9.0"))
