"""Slack通知スクリプト(決定論的・標準ライブラリのみ)。

ranking JSON からTOP5のBlock Kitメッセージを組み立て、
SLACK_WEBHOOK_URL(環境変数)へPOSTする。

usage: python scripts/notify_slack.py --date 2026-07-02 [--repo-root PATH] [--dry-run]

サイトURLは環境変数 SITE_BASE_URL、なければ site.config.json の site_base_url を使う。
"""
import argparse
import json
import os
import re
import sys
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

# ranking-tech-topics スキルの契約と同じslug規則
SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


def esc(s):
    """Slack mrkdwn のエスケープ(&, <, > のみ)。"""
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def safe_link_url(url):
    """mrkdwnリンクに安全に埋め込めるURLを返す。

    http/https 以外のスキームは None(リンク化しない)。
    リンク構文を壊す・偽リンクを注入できる文字(< > | 空白)はパーセントエンコードする。
    """
    try:
        if urlparse(url or "").scheme not in ("http", "https"):
            return None
    except ValueError:
        return None
    return (url.replace("<", "%3C").replace(">", "%3E")
               .replace("|", "%7C").replace(" ", "%20"))


def build_payload(ranking, site_base_url, article_exists):
    date = ranking["date"]
    base = site_base_url.rstrip("/")
    blocks = [{
        "type": "header",
        "text": {"type": "plain_text", "text": f"☀️ 今朝のテックダイジェスト TOP5 — {date}", "emoji": True},
    }]
    for item in ranking.get("top5", []):
        slug = item.get("slug") or ""
        links = []
        if SLUG_RE.match(slug) and article_exists(slug):
            links.append(f"<{base}/articles/{date}/{slug}.html|📖 解説を読む>")
        src = safe_link_url(item.get("url", ""))
        if src:
            links.append(f"<{src}|🔗 原文>")
        text = (f"*{item.get('rank', '?')}. {esc(item.get('title', '(無題)'))}*\n"
                f"{esc(item.get('reason', ''))}")
        if links:
            text += "\n" + " ・ ".join(links)
        blocks.append({"type": "section", "text": {"type": "mrkdwn", "text": text}})
    blocks.append({"type": "divider"})
    blocks.append({
        "type": "context",
        "elements": [{
            "type": "mrkdwn",
            "text": (f"<{base}/archive.html|過去のダイジェスト> | "
                     "本ダイジェストはAI(テックダイジェストBot)による自動生成です"),
        }],
    })
    return {"blocks": blocks}


def resolve_base_url(repo_root):
    base = os.environ.get("SITE_BASE_URL")
    if not base:
        cfg = Path(repo_root) / "site.config.json"
        if cfg.exists():
            base = json.loads(cfg.read_text(encoding="utf-8-sig")).get("site_base_url")
    if not base or "REPLACE_ME" in base:
        return None  # プレースホルダのまま通知して壊れたリンクを配るのを防ぐ
    return base


def main(argv=None):
    # Windowsコンソール(cp932)でも絵文字・日本語の出力で落ちないようにする
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--date", required=True, help="YYYY-MM-DD")
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--dry-run", action="store_true", help="送信せずペイロードを出力する")
    args = ap.parse_args(argv)
    root = Path(args.repo_root)

    ranking_path = root / f"state/ranking-{args.date}.json"
    if not ranking_path.exists():
        print(f"ERROR: {ranking_path} が見つかりません", file=sys.stderr)
        return 1
    ranking = json.loads(ranking_path.read_text(encoding="utf-8-sig"))
    if ranking.get("date") != args.date:
        print(f"ERROR: ranking JSON の date ({ranking.get('date')}) が --date ({args.date}) と一致しません",
              file=sys.stderr)
        return 1

    base = resolve_base_url(root)
    if not base:
        print("ERROR: SITE_BASE_URL 環境変数か site.config.json が必要です", file=sys.stderr)
        return 1

    def article_exists(slug):
        return (root / "docs" / "articles" / args.date / f"{slug}.html").exists()

    payload = build_payload(ranking, base, article_exists)

    if args.dry_run:
        print(json.dumps(payload, ensure_ascii=False, indent=1))
        return 0

    webhook = os.environ.get("SLACK_WEBHOOK_URL")
    if not webhook:
        print("ERROR: SLACK_WEBHOOK_URL 環境変数が未設定です", file=sys.stderr)
        return 1
    if not webhook.startswith("https://hooks.slack.com/"):
        # URL自体はトークンを含む秘密情報なのでエラーメッセージに含めない
        print("ERROR: SLACK_WEBHOOK_URL が不正です(https://hooks.slack.com/ で始まる必要があります)",
              file=sys.stderr)
        return 1

    req = urllib.request.Request(
        webhook,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as res:
            body = res.read().decode("utf-8", errors="replace")
            if res.status != 200:
                print(f"ERROR: Slack応答 {res.status}: {body[:200]}", file=sys.stderr)
                return 1
    except Exception as e:
        # 例外文字列にはWebhook URL(秘密)が含まれうるため、型名だけを出力する
        print(f"ERROR: Slack送信失敗: {type(e).__name__}", file=sys.stderr)
        return 1

    print("Slack通知を送信しました")
    return 0


if __name__ == "__main__":
    sys.exit(main())
