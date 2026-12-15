import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent
DEMO = ROOT / "example-route.json"


class CliTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.input = Path(work.name) / "capture.json"
        self.output = Path(work.name) / "report.html"

    def invoke(self, source=None):
        return subprocess.run([sys.executable, str(ROOT / "path_view.py"),
                               str(source or self.input), str(self.output)],
                              capture_output=True, text=True, timeout=10)

    def write(self, hops, label="Sample"):
        self.input.write_text(json.dumps({"label": label, "hops": hops}), encoding="utf-8")

    def test_sample_shows_gaps_timeouts_and_alternatives(self):
        result = self.invoke(DEMO)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("4 captured TTL(s), 1 gap(s)", result.stdout)
        page = self.output.read_text(encoding="utf-8")
        self.assertIn('<th scope="row">2</th><td>No replies', page)
        self.assertIn('<th scope="row">3</th><td>Not captured', page)
        self.assertIn('<th scope="row">4</th><td>2 responders', page)
        self.assertLess(page.index("198.51.100.7"), page.index("198.51.100.8"))
        self.assertIn("11.900 ms", page)
        self.assertNotIn("<script", page)

    def test_escapes_label_and_canonicalizes_ipv6(self):
        self.write([{"ttl": 1, "probes": [{"address": "2001:0db8::1", "rtt_ms": 0}]}],
                   '<script>alert("x")</script> & {rows}')
        result = self.invoke()
        self.assertEqual(result.returncode, 0, result.stderr)
        page = self.output.read_text(encoding="utf-8")
        self.assertIn("&lt;script&gt;", page)
        self.assertIn("&amp; {rows}", page)
        self.assertNotIn("<script", page)
        self.assertIn("<code>2001:db8::1</code>", page)

    def test_duplicate_ttl_rejected(self):
        self.write([{"ttl": 1, "probes": [None]}] * 2)
        result = self.invoke()
        self.assertEqual(result.returncode, 1)
        self.assertIn("TTL must be unique", result.stderr)
        self.assertFalse(self.output.exists())

    def test_bad_probe_values_rejected(self):
        for probe in [{"address": "example.net", "rtt_ms": 1},
                      {"address": "fe80::1%eth0", "rtt_ms": 1},
                      {"address": "192.0.2.3", "rtt_ms": True},
                      {"address": "192.0.2.3", "rtt_ms": float("nan")},
                      {"address": "192.0.2.3", "rtt_ms": -1}]:
            with self.subTest(probe=probe):
                self.write([{"ttl": 1, "probes": [probe]}])
                self.assertEqual(self.invoke().returncode, 1)
                self.assertFalse(self.output.exists())

    def test_json_with_ambiguous_duplicate_field_rejected(self):
        self.input.write_text('{"label":"old","label":"new","hops":[]}', encoding="utf-8")
        result = self.invoke()
        self.assertEqual(result.returncode, 1)
        self.assertIn("duplicate JSON key", result.stderr)
        self.assertFalse(self.output.exists())

    def test_existing_file_is_kept(self):
        self.output.write_text("original", encoding="utf-8")
        self.assertEqual(self.invoke(DEMO).returncode, 1)
        self.assertEqual(self.output.read_text(encoding="utf-8"), "original")


if __name__ == "__main__":
    unittest.main()
