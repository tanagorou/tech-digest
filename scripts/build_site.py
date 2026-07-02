"""サイト組立スクリプト(決定論的・標準ライブラリのみ)。

毎朝のパイプラインで ranking JSON と生成済み記事から
  - docs/index.html   (最新ランキング)
  - docs/archive.html (過去一覧。state/archive.json から全再生成)
  - state/covered.json (既出URLの記録。14日で削除)
を組み立てる。

usage: python scripts/build_site.py --date 2026-07-02 [--repo-root PATH]
"""
import argparse
import html
import json
import re
import sys
from datetime import date as date_cls, timedelta
from pathlib import Path
from urllib.parse import urlparse

# ranking-tech-topics スキルの契約と同じslug規則。契約違反のslugは「記事なし」として扱う
SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")

FIELD_LABELS = {
    "it-news": "ITニュース",
    "ai-llm": "AI・LLM",
    "dev": "開発技術",
    "infra-cloud": "インフラ・クラウド",
    "security": "セキュリティ",
}
WEEKDAYS_JA = ["月", "火", "水", "木", "金", "土", "日"]
COVERED_RETENTION_DAYS = 14

FOOTER_TEXT = (
    "本サイトの記事はAI(テックダイジェストBot)が原文をもとに自動生成した解説です。"
    "実装・対応の前には必ず一次情報をご確認ください。"
)

PAGE_TMPL = """<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>__TITLE__</title>
<style>
  :root { --bg:#f6f8fa; --card:#ffffff; --ink:#1f2328; --sub:#57606a; --accent:#0969da; --border:#d0d7de; }
  * { box-sizing:border-box; }
  body { margin:0; font-family:"Hiragino Kaku Gothic ProN","Noto Sans JP",Meiryo,sans-serif; background:var(--bg); color:var(--ink); line-height:1.9; }
  .site-bar { background:#24292f; color:#fff; padding:10px 16px; font-size:14px; font-weight:600; }
  .site-bar a { color:#fff; text-decoration:none; }
  main { max-width:760px; margin:0 auto; padding:24px 16px 48px; }
  h1 { font-size:1.4rem; }
  h2 { font-size:1.1rem; border-left:4px solid var(--accent); padding-left:10px; margin:28px 0 8px; }
  ol.ranking { list-style:none; padding:0; counter-reset: rank; }
  ol.ranking > li { background:var(--card); border:1px solid var(--border); border-radius:12px; padding:16px 20px; margin-bottom:12px; counter-increment: rank; position:relative; }
  ol.ranking > li::before { content: counter(rank); position:absolute; top:-10px; left:-10px; background:var(--accent); color:#fff; width:28px; height:28px; border-radius:50%; display:flex; align-items:center; justify-content:center; font-weight:700; font-size:0.9rem; }
  .badge { display:inline-block; background:var(--accent); color:#fff; border-radius:999px; padding:1px 10px; font-size:0.72rem; margin-right:6px; vertical-align:middle; }
  .title { font-weight:700; font-size:1.05rem; }
  a.title { color:var(--ink); text-decoration:none; }
  a.title:hover { color:var(--accent); }
  p.reason { margin:6px 0; font-size:0.9rem; color:var(--sub); }
  p.links { margin:4px 0 0; font-size:0.9rem; }
  p.links a { color:var(--accent); text-decoration:none; }
  ol.day-list { padding-left:1.4em; }
  ol.day-list a { color:var(--accent); text-decoration:none; }
  footer { margin-top:32px; font-size:0.8rem; color:var(--sub); text-align:center; }
  @media (max-width:600px){ main{ padding:16px 10px 40px; } }
</style>
</head>
<body>
<div class="site-bar"><a href="index.html">Tech Digest — 毎朝のITキャッチアップ</a></div>
<main>
__BODY__
<footer>__FOOTER__</footer>
</main>
</body>
</html>
"""


class BuildError(Exception):
    pass


def load_json(path, default=None):
    p = Path(path)
    if not p.exists():
        return default
    # utf-8-sig: WindowsでのBOM付き保存(メモ帳・PowerShell 5.1)にも耐える
    return json.loads(p.read_text(encoding="utf-8-sig"))


def safe_http_url(url):
    """http/https のURLのみ返す。javascript: 等の危険スキームは None(XSS防止)。"""
    try:
        if urlparse(url or "").scheme in ("http", "https"):
            return url
    except ValueError:
        pass
    return None


def dump_json(path, obj):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def date_ja(date_str):
    d = date_cls.fromisoformat(date_str)
    return f"{date_str}({WEEKDAYS_JA[d.weekday()]})"


def render_page(title, body):
    return (PAGE_TMPL
            .replace("__TITLE__", html.escape(title))
            .replace("__BODY__", body)
            .replace("__FOOTER__", html.escape(FOOTER_TEXT)))


def render_index(date_str, items):
    parts = [f"<h1>☀️ {html.escape(date_ja(date_str))} のTOP5</h1>", '<ol class="ranking">']
    for it in items:
        title = html.escape(it["title"])
        badge = html.escape(FIELD_LABELS.get(it["field"], it["field"]))
        article_href = html.escape(it["article_path"], quote=True) if it["article_exists"] else None
        safe_url = safe_http_url(it["url"])
        title_html = (f'<a class="title" href="{article_href}">{title}</a>'
                      if article_href else f'<span class="title">{title}</span>')
        links = []
        if article_href:
            links.append(f'<a href="{article_href}">📖 解説を読む</a>')
        if safe_url:
            links.append(f'<a href="{html.escape(safe_url, quote=True)}" target="_blank" rel="noopener">🔗 原文</a>')
        links_html = f'<p class="links">{" ・ ".join(links)}</p>' if links else ""
        parts.append(
            f'<li><span class="badge">{badge}</span>{title_html}'
            f'<p class="reason">{html.escape(it["reason"])}</p>'
            f'{links_html}</li>')
    parts.append("</ol>")
    parts.append('<p><a href="archive.html">過去のダイジェスト一覧 →</a></p>')
    return render_page("Tech Digest — 毎朝のITキャッチアップ", "\n".join(parts))


def render_archive(days):
    parts = ["<h1>過去のダイジェスト</h1>"]
    for day in days:
        parts.append(f"<h2>{html.escape(date_ja(day['date']))}</h2>")
        parts.append('<ol class="day-list">')
        for it in day["items"]:
            href = it["article_path"] if it["article_exists"] else safe_http_url(it["url"])
            if href:
                parts.append(f'<li><a href="{html.escape(href, quote=True)}">{html.escape(it["title"])}</a></li>')
            else:
                parts.append(f'<li>{html.escape(it["title"])}</li>')
        parts.append("</ol>")
    return render_page("過去のダイジェスト | Tech Digest", "\n".join(parts))


def update_covered(repo_root, date_str, ranking):
    """当日の全候補(なければtop5)を covered に追記し、古いものを削除する。"""
    root = Path(repo_root)
    candidates = load_json(root / f"state/candidates-{date_str}.json")
    if candidates and candidates.get("candidates"):
        new_entries = [{"date": date_str, "url": c.get("url", ""), "title": c.get("title", "")}
                       for c in candidates["candidates"] if c.get("url")]
    else:
        new_entries = [{"date": date_str, "url": t.get("url", ""), "title": t.get("title", "")}
                       for t in ranking.get("top5", []) if t.get("url")]

    covered = load_json(root / "state/covered.json", default={"covered": []})
    known = {e["url"] for e in covered["covered"]}
    for e in new_entries:
        if e["url"] not in known:
            covered["covered"].append(e)
            known.add(e["url"])

    cutoff = (date_cls.fromisoformat(date_str) - timedelta(days=COVERED_RETENTION_DAYS)).isoformat()
    covered["covered"] = [e for e in covered["covered"] if e["date"] >= cutoff]
    dump_json(root / "state/covered.json", covered)
    return len(covered["covered"])


def build_site(repo_root, date_str):
    root = Path(repo_root)
    ranking = load_json(root / f"state/ranking-{date_str}.json")
    if ranking is None:
        raise BuildError(f"state/ranking-{date_str}.json が見つかりません")

    items = []
    for t in ranking.get("top5", []):
        # 個々の項目のフィールド欠落・契約違反slugは、その項目を欠番相当として
        # 扱い(記事リンクなし)、その日の公開全体は止めない
        slug = t.get("slug") or ""
        slug_ok = bool(SLUG_RE.match(slug))
        items.append({
            "rank": t.get("rank"),
            "field": t.get("field", ""),
            "title": t.get("title", "(無題)"),
            "url": t.get("url", ""),
            "reason": t.get("reason", ""),
            "article_path": f"articles/{date_str}/{slug}.html" if slug_ok else "",
            "article_exists": slug_ok and (root / "docs" / "articles" / date_str / f"{slug}.html").exists(),
        })

    # archive.json: 当日分を差し替えで登録(冪等)
    archive = load_json(root / "state/archive.json", default={"days": []})
    archive["days"] = [d for d in archive["days"] if d["date"] != date_str]
    archive["days"].append({"date": date_str, "items": items})
    archive["days"].sort(key=lambda d: d["date"], reverse=True)
    dump_json(root / "state/archive.json", archive)

    (root / "docs").mkdir(parents=True, exist_ok=True)
    (root / "docs" / "index.html").write_text(render_index(date_str, items), encoding="utf-8")
    (root / "docs" / "archive.html").write_text(render_archive(archive["days"]), encoding="utf-8")
    covered_count = update_covered(root, date_str, ranking)

    return {
        "date": date_str,
        "items": len(items),
        "articles_present": sum(1 for i in items if i["article_exists"]),
        "archive_days": len(archive["days"]),
        "covered_entries": covered_count,
    }


def main(argv=None):
    # Windowsコンソール(cp932)でも日本語の出力で落ちないようにする
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--date", required=True, help="YYYY-MM-DD")
    ap.add_argument("--repo-root", default=".")
    args = ap.parse_args(argv)
    try:
        summary = build_site(args.repo_root, args.date)
    except BuildError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
