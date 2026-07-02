# CLAUDE.md

このリポジトリは「テックダイジェストBot」— 毎朝7時(JST)に定期実行されるClaude Codeエージェントが、日本のシステムエンジニア向けにIT技術ニュースを調査・解説・配信するパイプライン。

## 毎朝の実行手順(定期実行のエントリポイント)

今日の日付(JST)を `DATE`(YYYY-MM-DD)とする。

1. **調査** — researching-daily-tech-news スキルに従い `state/candidates-DATE.json` を作成する
2. **ランキング** — ranking-tech-topics スキルに従い `state/ranking-DATE.json` を作成する
3. **記事執筆** — top5 の各項目について writing-explainer-articles スキルに従い `docs/articles/DATE/<slug>.html` を作成する(原文取得に失敗した項目は欠番とし、繰り上げはしない)
4. **サイト組立** — `python3 scripts/build_site.py --date DATE` を実行する
5. **コミット&プッシュ** — state/ と docs/ の変更をコミットして main にプッシュする(GitHub Pages が自動公開)。コミットメッセージ: `Daily digest DATE`
6. **Slack通知** — `python3 scripts/notify_slack.py --date DATE` を実行する(`SLACK_WEBHOOK_URL` は実行環境のシークレット)

## 原則

- 各ステージの判断基準・出力契約は `.claude/skills/` のスキルに定義されている。スキルと矛盾する即興判断をしない
- 検証は各ステージ内で完結させる(「後で確認」を次ステージへ送らない)
- 手順の途中で失敗しても、それまでに保存したファイルは残す。取りこぼしは翌日の実行が `state/covered.json` と時間窓の拡大で回収する
- 手順5のプッシュに失敗した場合、covered.json の更新も配信されないため、翌日の実行が同じニュースを自然に再回収する(手動リカバリ不要)
- Slack通知の失敗は再試行1回まで。それでも失敗した場合、サイト更新は完了しているので実行全体は失敗扱いにしない(エラーは報告する)
- 実行終了時に、各ステージのセルフチェック結果・欠番・エラーをまとめて報告する

## 構成

| パス | 役割 |
|---|---|
| `.claude/skills/` | 判断系3ステージのスキル(調査 / ランキング / 記事執筆) |
| `scripts/build_site.py` | index/archive 生成 + covered.json 更新(決定論的) |
| `scripts/notify_slack.py` | Slack Block Kit 通知(`--dry-run` あり) |
| `state/` | ステージ間の受け渡しJSON(candidates / ranking / covered / archive) |
| `docs/` | GitHub Pages 公開ルート(index.html / archive.html / articles/) |
| `tests/` | スクリプトのユニットテスト |

## 開発コマンド

```bash
python3 -m unittest discover -s tests            # 全テスト
python3 scripts/build_site.py --date 2026-07-02  # サイト組立(要 state/ranking-*.json)
python3 scripts/notify_slack.py --date 2026-07-02 --dry-run  # 通知ペイロード確認(送信なし)
```

(Windowsでの開発時は `python3` を `python` または `py -3` に読み替える)

## シークレット・設定

- `SLACK_WEBHOOK_URL` — **リポジトリに置かない**(public のため)。定期実行環境のシークレットとして注入する
- サイトURL — `site.config.json` の `site_base_url`(または環境変数 `SITE_BASE_URL`)
- `.green*/` はスキル検証時のテスト成果物で、コミット対象外
