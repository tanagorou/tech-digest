"""notify_slack.py のテスト。

契約:
  build_payload(ranking, site_base_url, article_exists) が Slack Block Kit ペイロードを返す。
  main は --dry-run でペイロードをstdoutに出力し送信しない。
  Webhook URL未設定(かつ--dry-runでない)ときはエラー。
"""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import notify_slack  # noqa: E402
from test_build_site import make_ranking, DATE  # noqa: E402

BASE = "https://user.github.io/tech-digest"


class PayloadTest(unittest.TestCase):
    def test_payload_structure(self):
        ranking = make_ranking()
        payload = notify_slack.build_payload(
            ranking, BASE, article_exists=lambda slug: slug != "topic-5")
        blocks = payload["blocks"]
        self.assertEqual(blocks[0]["type"], "header")
        self.assertIn(DATE, blocks[0]["text"]["text"])
        sections = [b for b in blocks if b["type"] == "section"]
        self.assertEqual(len(sections), 5)
        # 記事がある項目は解説リンク付き
        self.assertIn(f"{BASE}/articles/{DATE}/topic-1.html", sections[0]["text"]["text"])
        # 欠番(topic-5)は解説リンクなし・原文リンクのみ
        self.assertNotIn("topic-5.html", sections[4]["text"]["text"])
        self.assertIn("https://example.com/news/5", sections[4]["text"]["text"])
        # タイトルと順位
        self.assertIn("1.", sections[0]["text"]["text"])
        self.assertIn("トピック1のタイトル", sections[0]["text"]["text"])

    def test_payload_escapes_slack_specials(self):
        ranking = make_ranking()
        ranking["top5"][0]["title"] = "A & B <C>"
        payload = notify_slack.build_payload(ranking, BASE, article_exists=lambda s: True)
        text = payload["blocks"][1]["text"]["text"]
        self.assertIn("A &amp; B &lt;C&gt;", text)

    def test_fewer_items(self):
        ranking = make_ranking(n_top=3)
        payload = notify_slack.build_payload(ranking, BASE, article_exists=lambda s: True)
        sections = [b for b in payload["blocks"] if b["type"] == "section"]
        self.assertEqual(len(sections), 3)

    def test_unsafe_scheme_url_not_linked(self):
        ranking = make_ranking()
        ranking["top5"][0]["url"] = "javascript:alert(1)"
        payload = notify_slack.build_payload(ranking, BASE, article_exists=lambda s: False)
        text = payload["blocks"][1]["text"]["text"]
        self.assertNotIn("<javascript:", text)

    def test_url_with_mrkdwn_specials_is_encoded(self):
        """URL中の | < > はmrkdwnリンク構文を壊す/偽リンク注入になるためエンコードする。"""
        ranking = make_ranking()
        ranking["top5"][0]["url"] = "https://real.example/x|偽> <https://phish.example|罠"
        payload = notify_slack.build_payload(ranking, BASE, article_exists=lambda s: False)
        text = payload["blocks"][1]["text"]["text"]
        self.assertNotIn("<https://phish.example|罠", text)
        self.assertIn("https://real.example/x%7C", text)

    def test_missing_slug_falls_back_to_source_link(self):
        """slug欠落の項目はクラッシュせず、解説リンクなし・原文リンクのみになる。"""
        ranking = make_ranking()
        del ranking["top5"][0]["slug"]
        payload = notify_slack.build_payload(ranking, BASE, article_exists=lambda s: True)
        text = payload["blocks"][1]["text"]["text"]
        self.assertNotIn("解説を読む", text)
        self.assertIn("https://example.com/news/1", text)


class MainTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "state").mkdir()
        (self.root / "docs" / "articles" / DATE).mkdir(parents=True)
        (self.root / f"state/ranking-{DATE}.json").write_text(
            json.dumps(make_ranking(), ensure_ascii=False), encoding="utf-8")
        (self.root / "site.config.json").write_text(
            json.dumps({"site_base_url": BASE}), encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def test_dry_run_prints_payload(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = notify_slack.main(["--date", DATE, "--repo-root", str(self.root), "--dry-run"])
        self.assertEqual(rc, 0)
        payload = json.loads(buf.getvalue())
        self.assertIn("blocks", payload)

    def test_missing_webhook_errors(self):
        import os
        os.environ.pop("SLACK_WEBHOOK_URL", None)
        rc = notify_slack.main(["--date", DATE, "--repo-root", str(self.root)])
        self.assertNotEqual(rc, 0)

    def test_missing_ranking_errors(self):
        rc = notify_slack.main(["--date", "2099-01-01", "--repo-root", str(self.root), "--dry-run"])
        self.assertNotEqual(rc, 0)

    def test_date_mismatch_errors(self):
        """--date と ranking JSON 内の date がずれていたら明示エラー(リンク不整合防止)。"""
        import io
        from contextlib import redirect_stderr
        bad = make_ranking()
        bad["date"] = "2026-07-01"
        (self.root / f"state/ranking-{DATE}.json").write_text(
            json.dumps(bad, ensure_ascii=False), encoding="utf-8")
        with redirect_stderr(io.StringIO()):
            rc = notify_slack.main(["--date", DATE, "--repo-root", str(self.root), "--dry-run"])
        self.assertNotEqual(rc, 0)

    def test_invalid_webhook_rejected_without_leaking_secret(self):
        """不正なWebhook URLは拒否し、エラー出力にURL(トークン)を含めない。"""
        import io
        import os
        from contextlib import redirect_stderr
        os.environ["SLACK_WEBHOOK_URL"] = "hooks.slack.com/services/T/B/SECRETTOKEN123"
        try:
            buf = io.StringIO()
            with redirect_stderr(buf):
                rc = notify_slack.main(["--date", DATE, "--repo-root", str(self.root)])
            self.assertNotEqual(rc, 0)
            self.assertNotIn("SECRETTOKEN123", buf.getvalue())
        finally:
            os.environ.pop("SLACK_WEBHOOK_URL", None)

    def test_replace_me_base_url_rejected(self):
        """site.config.json がプレースホルダのままなら通知せずエラー。"""
        import io
        from contextlib import redirect_stderr
        (self.root / "site.config.json").write_text(
            json.dumps({"site_base_url": "https://REPLACE_ME.github.io/tech-digest"}),
            encoding="utf-8")
        with redirect_stderr(io.StringIO()):
            rc = notify_slack.main(["--date", DATE, "--repo-root", str(self.root), "--dry-run"])
        self.assertNotEqual(rc, 0)

    def test_dry_run_survives_cp932_console(self):
        """Windowsコンソール(cp932)でも絵文字入りペイロード出力がクラッシュしないこと。"""
        import os
        import subprocess
        script = Path(__file__).resolve().parents[1] / "scripts" / "notify_slack.py"
        env = dict(os.environ, PYTHONIOENCODING="cp932")
        proc = subprocess.run(
            [sys.executable, str(script), "--date", DATE,
             "--repo-root", str(self.root), "--dry-run"],
            capture_output=True, env=env)
        self.assertEqual(proc.returncode, 0, msg=proc.stderr.decode(errors="replace"))


if __name__ == "__main__":
    unittest.main()
