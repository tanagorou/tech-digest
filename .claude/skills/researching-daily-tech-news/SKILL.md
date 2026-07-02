---
name: researching-daily-tech-news
description: Use when researching the day's IT/tech news to build the candidate list for the tech-digest morning run. テックダイジェストの毎朝の「調査」ステージで使用。
---

# 毎朝のテックニュース調査

## Overview

過去24時間のIT技術ニュースを調査し、後段のランキング選定(ranking-tech-topics)が機械的に処理できる候補リストJSONを `state/candidates-YYYY-MM-DD.json` に保存する。

**核心原則: 検証はこのステージで完結させる。** URL・公開日・裏取りが確定できない候補は、確定させるか捨てるかの二択。「要確認」「ランキング時に確認」を後段へ送った時点でこのステージの失敗。

## 手順

### 1. 時間窓と既出確認
- 時間窓 = 実行時刻(JST)から遡って24時間。`state/covered.json` の最新 date が24時間より前なら、そこまで窓を広げる。**covered.json が存在しない初回実行では窓を48時間とする。**
- covered.json の形式は次のとおり(更新はサイト組立スクリプト build_site.py がサイト組立時に行う。調査ステージは読むだけ):

```json
{ "covered": [ { "date": "2026-07-01", "url": "https://example.com/article", "title": "記事タイトル" } ] }
```

- 既出判定: 正規化後のURLが一致する、またはタイトルが同一の発表を指すニュースは候補にしない。既出話題の続報は、新しい事実が出た場合のみ新候補にでき、summary に続報である旨を書く。

### 2. 必須巡回(毎回すべて確認する)
| 種別 | ソース |
|---|---|
| 日本語 | Publickey / ITmedia NEWS / Zennトレンド / はてなブックマーク「テクノロジー」人気 |
| 英語 | Hacker News フロントページ / Techmeme |
| セキュリティ | The Hacker News または BleepingComputer / JPCERT/CC 注意喚起 |
| 公式 | AWS What's New / Azure Updates / GitHub Blog / 主要AIラボ公式ブログ |

403/404等で取得に失敗したら、検索経由または代替ソースへ切り替えて続行し、失敗と代替を research_log に記録する。1ソースの失敗で調査全体を止めない。

### 3. 分野別検索(日英 各5分野 = 10クエリ以上)
各クエリに昨日または今日の日付を含める。テンプレート:

| 分野 | 英語 | 日本語 |
|---|---|---|
| it-news | "tech industry regulation acquisition announcement <昨日の日付>" | 「IT業界 発表 買収 規制 <昨日の日付>」 |
| ai-llm | "AI LLM model release announcement <昨日の日付>" | 「生成AI LLM 発表 <昨日の日付>」 |
| dev | "programming language framework release <昨日の日付>" | 「プログラミング フレームワーク リリース <昨日の日付>」 |
| infra-cloud | "AWS Azure GCP Kubernetes GA release <昨日の日付>" | 「クラウド 障害 新機能 <昨日の日付>」 |
| security | "CVE vulnerability exploited patch <昨日の日付>" | 「脆弱性 注意喚起 攻撃 <昨日の日付>」 |

### 4. 裏取りと日付確認(候補に入れる前に完了させる)
- まとめ記事・無名ブログで発見したニュースは、公式発表または大手メディアの**記事個別URL**で裏取りしてから候補化する。裏取りできなければ捨てる。
- 日付確認の証拠レベル: 個別記事ページまたは公式発表の記載が原則。信頼できる大手メディア・公式サイトの**一覧ページの日付表記でも確認可**とし、その場合は date_source に「◯◯一覧ページの日付表記」と書く。
- 日付を確定できない候補は捨てる。
- 調査は15分以内を目安に切り上げ、その時点で検証が完了している候補のみで出力を確定する。

## 出力契約

`state/candidates-YYYY-MM-DD.json` に保存する。キー名・構造はこの通り(言い換え・追加セクション不可):

```json
{
  "schema_version": 1,
  "date": "2026-07-02",
  "window": { "from": "2026-07-01T07:00+09:00", "to": "2026-07-02T07:00+09:00" },
  "candidates": [
    {
      "id": "c01",
      "field": "security",
      "title": "OpenSSLに深刻な脆弱性、修正版公開",
      "url": "https://openssl-library.org/news/secadv/20260701.txt",
      "source_name": "openssl.org",
      "published_at": "2026-07-01T22:30+09:00",
      "date_source": "公式アドバイザリ記載の日付",
      "info_type": "primary",
      "summary": "一行要旨(80字以内)",
      "why_it_matters": "日本のSEにとってなぜ重要か(1〜2文)",
      "signals": { "official": true, "multi_source": true, "hn_points": null }
    }
  ],
  "backlog": [],
  "research_log": [
    { "step": 1, "tool": "WebFetch", "target": "https://www.publickey1.jp/", "result": "候補2件を発見", "fallback": null }
  ],
  "self_check": {
    "all_urls_are_article_urls": true,
    "all_dates_confirmed": true,
    "fields_valid": true,
    "dedup_against_covered": true,
    "secondary_primary_source_searched": true,
    "candidate_count": 18,
    "notes": ""
  }
}
```

フィールド規則:
- `id`: c01, c02… の連番。
- `field`: 次の5値から必ず1つ。`it-news`(業界動向・ビジネス・法規制) / `ai-llm`(AIモデル・AI開発ツール) / `dev`(言語・フレームワーク・開発手法) / `infra-cloud`(クラウド・インフラ・運用) / `security`(脆弱性・攻撃・インシデント)。境界規則: **実際の脆弱性・攻撃・インシデントの事実があるものを `security`** とし、セキュリティリスクの議論・意見は元の製品分野に置く(例: OSSメンテナ交代を巡るサプライチェーンリスクの議論 → `dev`)。AI製品の新機能は `ai-llm`。1候補=1分野、複合タグ不可。
- `url`: 記事個別URL。トップページURLは不可。**正規化して記録する**: 末尾スラッシュとトラッキング用クエリパラメータ(utm_* 等)を除去する。
- `published_at`: 時刻(タイムゾーン付き)が得られた場合はJSTに変換した ISO 8601。日付のみしか確認できない場合は `YYYY-MM-DD`(JSTの日付として扱う)。「頃」「直近」等の代わりに使える曖昧値は存在しない。
- **窓との整合は機械的に判定する**: 窓は from < published_at ≦ to の半開区間として扱う(from ちょうどは前日分、to ちょうどは当日分)。candidates に入れられるのは published_at の値がこの区間内にある候補だけ。
- 日付のみの published_at は、JSTのその日 0:00〜24:00 の区間として扱う。**窓開始日の「日付のみ」候補は窓内と確定できないため candidates に入れない**(窓内の日時を持つ報道記事URLで候補化するか、backlog(c) へ)。窓終了日(当日)の「日付のみ」は、実行時の巡回でページ掲載を確認していれば窓内と判定してよく、その旨を date_source に書く。「米国のタイムゾーンならJSTでは窓内のはず」のようなTZ解釈での判定は禁止。
- `info_type`: `primary` は **url 自体が当事者の一次ソースである場合のみ**。一次ソースの存在を確認できても url が報道記事なら `secondary` とし、確認した一次URLを summary の末尾に記す(可能なら url を一次ソースに差し替えて primary にする)。噂・未確認情報は candidates に入れない(重要なら backlog へ)。意見・経験談記事は記事自体の存在が一次事実なので `primary` とし、summary に「意見記事」と明記する。
- `signals`: `official`(公式発表か)、`multi_source`(複数媒体が報じたか)、`hn_points`(HNポイント。無ければ null)。
- 新製品・新モデル・新フレームワークの発表候補では、**提供状況(GA/ベータ/未提供)と性能主張の根拠(自社発表/第三者)を summary または why_it_matters に必ず書く**(後段のハイプ減点判定の入力になる)。
- 1ニュース=1候補。複数の独立した発表を1候補に束ねない。
- `backlog`: candidates に入れられないが言及価値が高いもの。対象は (a) GA予告・大型の続報予定、(b) 窓外の発表が窓内に国内外メディアで話題化したもの、(c) 窓内の可能性が高いが公開日時を機械的に確定できない境界事例。candidates と同じスキーマ+`note`(理由。(c)の場合は確定できない理由と翌日実行での再確認条件)。窓内の日時を持つ報道記事URLが確保できるニュースは backlog ではなく candidates(secondary)にする。**(c) に置く前に、次の3点探索を必ず実施し、それぞれを `[(c)探索point1]`〜`[(c)探索point3]` のタグ付きで research_log の独立したステップとして記録する(note への記載だけでは記録にならない):** (1) 発表元の公式サイトの日付付き一覧ページ(blog / changelog / news)の確認、(2) 英語での報道検索 — 最低2クエリ(発表名のみ / 発表名+announcement・release)を実行し、ヒットした媒体名と記事日付をすべて記録する、(3) 日本語での報道検索。いずれかで窓内の日時が得られたら candidates(secondary)へ、窓外と確定したら (b) または破棄へ分類する。3点すべてのタグ付き記録なしに (c) へ置くことはできない。
- summary の80字制限は要旨部分に適用し、secondary の一次URL追記(「一次: <URL>」の形式)は字数に含めない。
- 日付やURLを確定できず破棄した注目候補(HN高ポイント等のシグナルがあるもの)は、破棄理由を research_log に記録する。
- 件数目標: candidates 15〜25件、各分野2件以上。検索しても分野の該当がない場合は research_log に「該当なし」と記録する(件数合わせの創作はしない)。

## 出力前セルフチェック

以下を確認し、結果を self_check に記録してから保存する:
1. 全候補の url が正規化済みの記事個別URLである
2. 全候補の published_at の値が window の from〜to の範囲内にあることを**機械的に比較**して確認した(解釈での上書き禁止。判定に迷った経緯があれば notes に書く)。窓終了日の日付のみ候補すべてについて、date_source に巡回確認の文言があることも確認した
3. field が5値のいずれかで、1候補1分野になっている
4. covered.json の既出と重複していない
5. secondary の候補すべてに一次ソースの探索を試みた。**candidates と backlog を合算した** secondary の総数と一次URLを記載できた件数を**機械集計**して notes に書き(集計対象の id も列挙する)、未記載の候補は個別に理由を notes または research_log に残した
6. candidate_count に件数を記録し、分野カバー状況(各分野の件数)を notes に書いた
7. 全候補の summary の要旨部(「一次: URL」を除く)が80字以内であることを機械チェックした
