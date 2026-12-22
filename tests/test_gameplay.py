import csv
import io
import json
import os
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import Mock, patch
import runpy
import tempfile
import unittest
from pathlib import Path

skill = Path(__file__).resolve().parents[1] / "skills/roblox-gameplay"
curve = runpy.run_path(str(skill / "scripts/curve.py"))


class GameplayIntakeTest(unittest.TestCase):
    def setUp(self):
        self.instructions = (skill / "SKILL.md").read_text()
        self.prompts = [
            block for block in self.instructions.split("\n\n") if block.startswith("> ")
        ]

    def test_balance_explains_the_reference_before_asking_in_one_reply(self):
        opening = self.prompts[0]
        explanation, question, choices = opening.split("\n>\n")
        self.assertIn("a game whose progression you want to follow", explanation)
        self.assertIn("use those timings to tune the pacing of your own game", explanation)
        self.assertEqual(question, "> **How would you like to analyze the video?**")
        self.assertEqual(opening.count("?"), 1)
        self.assertEqual(len(choices.splitlines()), 2)

    def test_balance_opens_with_two_analysis_choices(self):
        opening = self.prompts[0]
        self.assertEqual(len([s for s in opening.splitlines() if s.startswith("> ") and s[2].isdigit()]), 2)
        self.assertIn("1. **Use the NAAG Studio API (recommended)**", opening)
        self.assertIn("2. **Analyze locally**", opening)
        self.assertNotRegex(opening.replace("NAAG Studio API", "").lower(), r"dashboard|saved|library|csv|playtest|studio|token")
        self.assertIn("Existing references require an explicit request", self.instructions)
        self.assertIn("existing authorized access", self.instructions)

    def test_member_choices_precede_token_setup(self):
        choices = self.prompts[1]
        for expected in ("https://discord.gg/", "Continue with Discord", "Here in chat",
                         "On the website", "https://naagstudio.com/game-progression/#upload"):
            self.assertIn(expected, choices)
        self.assertNotIn("token", choices.lower())
        self.assertIn("indefinitely", self.prompts[2])
        self.assertIn("https://naagstudio.com/privacy", self.prompts[2])
        self.assertNotIn("?", self.prompts[2])
        self.assertIn("Create token", self.prompts[3])
        self.assertNotIn("May NAAG Studio", self.instructions)
        self.assertNotIn("Can I upload this progression", self.instructions)

    def test_public_skill_does_not_bundle_reference_datasets(self):
        for file in skill.rglob("*"):
            if not file.is_file() or "__pycache__" in file.parts:
                continue
            self.assertIn(file.suffix, {".py", ".md", ".luau", ".yaml", ""}, file)
            self.assertNotRegex(file.read_text(), r"(?i)(?:naagstudio\.com|intelfy\.co)/(?:api/)?progression\b|/Users/|/var/lib/intelfy")


class ProgressionTest(unittest.TestCase):
    def test_segments_and_repeats(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "source.csv"
            src.write_text(
                "video_seconds,event,item,evidence,segment,status\n45,start,,control,1,model_estimate\n47,prompt,B,shop,1,model_estimate\n50,purchase,B,charge,1,model_estimate\n56,purchase,B,charge,1,model_estimate\n58,cut,,skip,2,model_estimate\n59,upgrade,C,tier,2,model_estimate\n"
            )
            with self.assertRaises(ValueError):
                curve["targets"](src)
            ref = curve["targets"](src, segment="1")
            self.assertEqual([r["interval_seconds"] for r in ref], [5, 6])
            self.assertEqual(
                curve["targets"](src, segment="2")[0]["anchor"], "relative only"
            )
            mapping = Path(d) / "mapping.csv"
            mapping.write_text("target_id,game_event\ns1-r3,first\ns1-r4,second\n")
            runs = Path(d) / "runs.csv"
            runs.write_text(
                "strategy,run_id,game_event,seconds\nslow,1,start,0\nslow,1,first,9\nslow,2,start,0\nfast,1,start,0\nfast,1,first,4\n"
            )
            x = curve["compare"](ref, mapping, runs)
            self.assertEqual(
                [(r["delta_s"], r["reached"], r["trials"]) for r in x],
                [(4, 1, 2), (None, 0, 2), (-1, 1, 1), (None, 0, 1)],
            )
            self.assertEqual(curve["safe"](" =BAD()"), "' =BAD()")
            with self.assertRaises(ValueError):
                curve["seconds"]("NaN")

    def test_independent_recording_preserves_separate_steps(self):
        model = runpy.run_path(str(skill / "scripts/model_csv.py"))
        contribute = runpy.run_path(str(skill / "scripts/contribute.py"))
        game = "https://www.roblox.com/games/12345"
        kinds = ["start", "acquire", "milestone", "deposit", "hatch", "equip", "income"]
        raw = json.dumps({"events": [
            dict(s=i // 2, event=k, item=k, evidence="private text")
            for i, k in enumerate(kinds)
        ]}).encode()
        rows = model["convert"](raw, 10, game + "?privateServerLinkCode=example")
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "test.csv"
            with src.open("w", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(model["FIELDS"])
                writer.writerows(rows)
            result = curve["targets"](src)
            self.assertEqual([x["event"] for x in result], kinds[1:])
            self.assertEqual([x["target_seconds"] for x in result], [0, 1, 1, 2, 2, 3])
            self.assertTrue(all(x["status"] == "model_estimate" for x in result))
            content = contribute["prepare"](src, game)
            self.assertNotIn(b"private text", content)
            self.assertNotIn(b"privateServerLinkCode", content)
            self.assertEqual(json.loads(content)["game"], game)
            with self.assertRaises(ValueError):
                contribute["prepare"](src, "https://www.roblox.com/games/67890")

    def test_missing_token_prompts_without_a_request(self):
        main = runpy.run_path(str(skill / "scripts/member.py"))["main"]
        request = Mock()
        with (
            patch.dict(main.__globals__, request=request),
            patch.dict(os.environ, clear=True),
            patch("sys.argv", ["member.py", "--check-auth"]),
            redirect_stderr(io.StringIO()) as errors,
            self.assertRaises(SystemExit),
        ):
            main()
        request.assert_not_called()
        self.assertIn("https://naagstudio.com/game-progression/#api", errors.getvalue())
        self.assertIn("Continue with Discord", errors.getvalue())
        self.assertIn("Create token, then Copy", errors.getvalue())
        self.assertIn("private skill chat", errors.getvalue())
        self.assertNotIn("INTELFY_TOKEN", errors.getvalue())

    def test_pasted_pat_overrides_stale_environment_without_echo(self):
        main = runpy.run_path(str(skill / "scripts/member.py"))["main"]
        token = "igp_" + "X" * 41 + "_-"
        connection = Mock()
        response = connection.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = b'{"member":true}'
        with (
            patch.dict(main.__globals__, HTTPSConnection=connection),
            patch.dict(os.environ, INTELFY_TOKEN="stale"),
            patch("sys.stdin", io.StringIO(token + "\n")),
            patch("sys.argv", ["member.py", "--check-auth", "--token-stdin"]),
            redirect_stdout(io.StringIO()) as out,
            redirect_stderr(io.StringIO()) as errors,
        ):
            main()
        connection.assert_called_once_with("naagstudio.com", timeout=180)
        connection.return_value.request.assert_called_once_with(
            "GET", "/game-progression/api/v1/me", body=None,
            headers={"Authorization": "Bearer " + token},
        )
        self.assertIn("verified", out.getvalue())
        self.assertNotIn(token, out.getvalue() + errors.getvalue())

    def test_other_credentials_are_not_forwarded(self):
        main = runpy.run_path(str(skill / "scripts/member.py"))["main"]
        connection = Mock()
        for value in ("", "unrelated_secret", "igp_bad", "igp_" + "a" * 42 + ";"):
            with (
                patch.dict(main.__globals__, HTTPSConnection=connection),
                patch("sys.stdin", io.StringIO(value)),
                patch("sys.argv", ["member.py", "--check-auth", "--token-stdin"]),
                self.assertRaises(RuntimeError) as error,
            ):
                main()
            if value:
                self.assertNotIn(value, str(error.exception))
        connection.assert_not_called()

    def test_daily_limit_shows_delay_without_retry_or_login(self):
        main = runpy.run_path(str(skill / "scripts/member.py"))["main"]
        connection = Mock()
        response = connection.return_value.getresponse.return_value
        response.status = 429
        response.getheader.return_value = "121"
        with (
            patch.dict(main.__globals__, HTTPSConnection=connection),
            patch.dict(os.environ, INTELFY_TOKEN="igp_synthetic"),
            self.assertRaisesRegex(RuntimeError, "HTTP 429.*two videos.*3 minutes") as error,
        ):
            main.__globals__["request"]("POST", "uploads")
        self.assertNotIn("Create token", str(error.exception))
        connection.return_value.request.assert_called_once()

    def test_only_unauthorized_responses_prompt_for_sign_in(self):
        main = runpy.run_path(str(skill / "scripts/member.py"))["main"]
        for status in (401, 403, 503):
            connection = Mock()
            connection.return_value.getresponse.return_value.status = status
            with (
                self.subTest(status=status),
                patch.dict(main.__globals__, HTTPSConnection=connection),
                patch.dict(os.environ, INTELFY_TOKEN="igp_expired"),
                patch("sys.argv", ["member.py", "--check-auth"]),
                self.assertRaises(RuntimeError) as err,
            ):
                main()
            message = str(err.exception)
            self.assertIn(f"HTTP {status}", message)
            self.assertEqual("https://naagstudio.com/game-progression/#api" in message, status == 401)
            self.assertNotIn("igp_expired", message)

    def test_auth_only_never_submits(self):
        main = runpy.run_path(str(skill / "scripts/member.py"))["main"]
        request = Mock(return_value={"member": True})
        with (
            patch.dict(main.__globals__, request=request),
            patch.dict(os.environ, INTELFY_TOKEN="igp_synthetic"),
            patch("sys.argv", ["member.py", "--check-auth"]),
            redirect_stdout(io.StringIO()) as output,
        ):
            main()
            request.assert_called_once_with("GET", "me")
            self.assertNotIn("igp_synthetic", output.getvalue())
            self.assertNotIn("Create token", output.getvalue())
