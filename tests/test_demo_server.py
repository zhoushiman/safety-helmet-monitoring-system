"""Zero-dependency checks for the offline replay server and bundled assets."""

from __future__ import annotations

import json
import sys
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "demo"))
from demo_server import Handler  # noqa: E402


class DemoServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    def get(self, path):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=5) as response:
            return response.status, response.headers.get("Content-Type", ""), response.read()

    def test_health_describes_historical_replay(self):
        status, content_type, body = self.get("/api/health")
        self.assertEqual(status, 200)
        self.assertIn("application/json", content_type)
        self.assertEqual(json.loads(body), {"status": "ok", "mode": "historical_replay"})

    def test_index_has_project_title_and_replay_disclosure(self):
        status, content_type, body = self.get("/")
        text = body.decode("utf-8")
        self.assertEqual(status, 200)
        self.assertIn("text/html", content_type)
        self.assertIn("安全帽智能监测与告警系统", text)
        self.assertIn("离线回放演示", text)
        self.assertIn("不表示当前再次连接", text)

    def test_original_redacted_detection_image_is_served(self):
        status, content_type, body = self.get("/assets/detection_person.png")
        self.assertEqual(status, 200)
        self.assertEqual(content_type, "image/png")
        self.assertGreater(len(body), 100_000)
        self.assertEqual(body[:8], b"\x89PNG\r\n\x1a\n")

    def test_dashboard_script_references_all_four_alert_steps(self):
        status, _, body = self.get("/app.js")
        text = body.decode("utf-8")
        self.assertEqual(status, 200)
        for phrase in ("声光报警", "语音提醒", "证据留存", "重新播放告警链路"):
            self.assertIn(phrase, text)


if __name__ == "__main__":
    unittest.main()
