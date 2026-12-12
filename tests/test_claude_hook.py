import io
import json
import tempfile
import unittest
from pathlib import Path

from checkgate import Controller
from claude_hook import evaluate_stop_hook, run_cli
from demo import make_fixture


class ClaudeHookTests(unittest.TestCase):
    def test_noop_without_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(evaluate_stop_hook({"cwd": tmp}))

    def test_noop_when_stop_hook_already_active(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = make_fixture(Path(tmp) / "demo")
            self.assertIsNone(
                evaluate_stop_hook({"cwd": str(project), "stop_hook_active": True})
            )

    def test_blocks_when_checks_pending_then_allows_once_passed(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = make_fixture(Path(tmp) / "demo")
            blocked = evaluate_stop_hook({"cwd": str(project)})
            self.assertIsNotNone(blocked)
            self.assertEqual(blocked["decision"], "block")
            self.assertIn("unit", blocked["reason"])

            controller = Controller(project)
            for name in controller.policy["required"]:
                res = controller.run(name)
                self.assertTrue(res.get("executed") or res.get("reused"))

            self.assertIsNone(evaluate_stop_hook({"cwd": str(project)}))

    def test_cli_reads_stdin_and_emits_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = make_fixture(Path(tmp) / "demo")
            out = io.StringIO()
            code = run_cli(io.StringIO(json.dumps({"cwd": str(project)})), out)
            self.assertEqual(code, 0)
            payload = json.loads(out.getvalue())
            self.assertEqual(payload["decision"], "block")


if __name__ == "__main__":
    unittest.main()
