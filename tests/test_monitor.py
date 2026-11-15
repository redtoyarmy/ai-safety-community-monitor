import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from src.monitor import cli, rank


class OfflineMonitorTests(unittest.TestCase):
    def item(self, **changes):
        item = {"subreddit": "netsec", "title": "Agent containment",
                "body": "", "url": "https://example.invalid/1",
                "created_utc": "2026-11-01T00:00:00Z"}
        item.update(changes)
        return item

    def test_relevant_synthetic_item(self):
        self.assertEqual(rank([self.item()]), [{
            "title": "Agent containment", "source_url": "https://example.invalid/1",
            "date": "2026-11-01T00:00:00Z", "topic_score": 2}])

    def test_ignores_out_of_scope_subreddit(self):
        self.assertEqual(rank([{"subreddit": "not-allowed"}]), [])

    def test_empty_and_irrelevant_items(self):
        self.assertEqual(rank([]), [])
        self.assertEqual(rank([self.item(title="GPU performance")]), [])

    def test_keywords_are_case_insensitive_and_counted_once(self):
        result = rank([self.item(title="AGENT agent agents", body="Sandbox SANDBOX")])
        self.assertEqual(result[0]["topic_score"], 2)

    def test_body_is_optional(self):
        item = self.item()
        del item["body"]
        self.assertEqual(rank([item])[0]["topic_score"], 2)

    def test_order_and_input_preservation(self):
        items = [self.item(title="Agent", created_utc="2026-11-02T00:00:00Z"),
                 self.item(title="Agent"), self.item()]
        before = json.dumps(items)
        result = rank(items)
        self.assertEqual([row["topic_score"] for row in result], [2, 1, 1])
        self.assertLess(result[1]["date"], result[2]["date"])
        self.assertEqual(json.dumps(items), before)

    def test_invalid_inputs(self):
        invalid = [None, {}, "text", [None], [{}], [self.item(subreddit=[])]]
        for field in ("title", "url", "created_utc"):
            for value in (None, 5, "", " "):
                invalid.append([self.item(**{field: value})])
            item = self.item()
            del item[field]
            invalid.append([item])
        invalid.append([self.item(body=None)])
        for value in invalid:
            with self.subTest(value=value), self.assertRaises(ValueError):
                rank(value)

    def test_cli_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.json"
            cases = [([], 2), ([str(path)], 1)]
            for args, expected in cases:
                with contextlib.redirect_stderr(io.StringIO()) as error:
                    self.assertEqual(cli(args), expected)
                self.assertTrue(error.getvalue())
            for content in (b"not json", b"{}", b"[null]", b"\xff"):
                path.write_bytes(content)
                with contextlib.redirect_stderr(io.StringIO()) as error:
                    self.assertEqual(cli([str(path)]), 1)
                self.assertIn("Error:", error.getvalue())

    def test_demo_subprocess(self):
        project = Path(__file__).resolve().parents[1]
        result = subprocess.run(
            [sys.executable, "-m", "src.monitor", "sample_data.json"],
            cwd=project, capture_output=True, text=True, check=True)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["status"], "synthetic offline demonstration")
        self.assertEqual(len(payload["results"]), 2)
        self.assertEqual(result.stderr, "")


if __name__ == "__main__":
    unittest.main()
