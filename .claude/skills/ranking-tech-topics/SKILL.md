---
name: ranking-tech-topics
description: Use when selecting and ranking the day's TOP5 topics from the tech-digest candidate list. 調査済み候補リストから本日のTOP5を選定する「ランキング」ステージで使用。
---

# TOP5ランキング選定

## Overview

researching-daily-tech-news が生成した candidates JSON を入力に、本日のTOP5を選定して `state/ranking-YYYY-MM-DD.json` に保存する。後段(記事執筆・Slack通知)はこのJSONをそのまま機械処理する。

**核心原則: 印象で選ばず、固定ルーブリックで全候補を採点し、スコアと固定手順で決める。** 同じ候補リストなら誰が何回実行しても同じTOP5・同じ順位になるのが合格ライン。

採点・選定の対象は candidates のみ。**backlog の項目は採点・選定・id網羅チェックの対象外。**

## 採点ルーブリック(全候補に4軸すべて適用)

impact は「影響の深さ(対応がどれだけ深刻・必須か)」、reach は「影響される読者の広さ」。混同しない。

| 軸 | 5 | 4 | 3 | 2 | 1 |
|---|---|---|---|---|---|
| impact(影響の深さ) | 対象読者は今日〜今週中の対応が必須 | 現行の技術選定・運用に直接影響 | 中期的にスキル・設計へ影響 | 知っておくと良い | 実務への影響なし |
| urgency(緊急度) | 実害が今ある(悪用確認済み脆弱性・進行中の攻撃・広範囲障害) | 期限つき対応(パッチ推奨・移行期限) | 計画的対応でよい | 情報収集で足りる | 急がない |
| novelty(新規性) | 業界の前提を変える初出 | メジャーバージョン・新カテゴリ | 既存の大幅改善 | 定常アップデート | 既知の再確認 |
| reach(読者の広さ) | ほぼすべてのSE | 広い職種(Web系全般など) | 特定領域の多数 | ニッチ | ごく一部 |

境界の目安:
- impact: 4は「対象読者に具体的な作業・設計変更・移行計画が発生する」場合のみ。新しい選択肢が増えるだけ(新モデル・新インスタンスの登場等)は 3。
- reach: 特定用途向けのツール(コーディング特化・GPU運用等)は、利用者候補が多くても 3。
- urgency: 悪用未確認で「即時アップデート推奨」のみ → 4。悪用確認・進行中の攻撃・広範囲障害 → 5。**復旧・収束済みの障害は5に該当しない**(事後の影響確認のみなら3)。
- urgency: **採用が任意で、読者側に確認・対応作業が発生しないもの(新モデル・新機能・新インスタンス・定常リリースの公開)は、公開済み・即利用可かどうかを問わず → 1。**「情報収集の価値」は urgency に加点しない(それは novelty と impact で評価する)。urgency=2以上を付けられるのは、読者側に何らかの確認・判断・作業が求められる場合のみ。
- novelty(セキュリティ・障害系): 既知製品の新規重大CVE → 3、障害・注意喚起 → 2、定常パッチ → 1。
- **話題性(HNポイント・SNSトレンド)はどの軸にも加点しない。** 注目度への言及は reason の中でのみ行う。
- 情報不足の候補(詳細未公表のインシデント等)は「現時点で確定している事実」のみで採点する。続報待ちと判断した場合は、その条件を reason または revisit_condition に書く。

### ハイプ減点(適用範囲を守って機械的に)
**適用対象は「性能・優位性を主張する新製品・新モデル・新フレームワークの発表」のみ。** 確立した製品のバージョンアップ(ベータ・RC含む)や定常的なOSSリリースには適用しない。
- 適用例: 未提供+自社ベンチマークのみの新モデル発表 / SNS話題のみで採用実績のない新フレームワーク
- 非適用例: TypeScript等の確立した製品のメジャーバージョンβ公開 / 既存モデル系列の新版リリース(公開済み・即利用可)

対象のうち次の2つ以上に該当する候補は、impact と novelty をそれぞれ最大3とし、`hype_discount_applied: true` を記録する:
- 性能主張の根拠が自社発表ベンチマークのみ
- 一般提供・API提供が未開始
- プロダクション採用実績が確認できない
- 注目の根拠がSNS話題性のみ

### セキュリティ優先規則
urgency=5 に該当する `security` 候補は、スコア順位・分野バランスに関係なくTOP5に入れる。**「セキュリティは1枠まで」という上限規則は存在しない。** 該当が複数あれば複数入れる(6件以上ある異常日はスコア上位5件とし、validation.notes にその旨を記録)。

## 選定手順(この順で機械的に)

1. 全候補を採点し、total_score(4軸合計)と hype_discount_applied を記録する
2. total_score 降順に並べる。同点は urgency → reach → impact → published_at が新しい順(日付のみの値は 00:00 JST とみなす)で決める
3. セキュリティ優先規則の該当候補をTOP5に確定し、残り枠を手順2の並び順で埋める
4. 分野バランス制約を適用する: top5内の同一 field は最大2件(手順3で確定した候補は入替対象にしない)。違反時は、超過分野の非確定・最下位候補を、top5未登場分野で最高スコアの候補と入れ替える。超過が複数あれば上位の超過から順に適用する
5. 入替後、top5 を total_score 降順(同点は手順2のタイブレーク)で並べ直して rank を振る。外れた候補はスコア順の列に戻す
6. その列の6〜7位を runners_up(2件。候補が足りない日は可能な数)にする
7. 残り全候補を excluded にする。候補が5件未満の日は top5 を可能な数とし、validation.notes に記録する

## 出力契約

`state/ranking-YYYY-MM-DD.json` に保存する。キー名はこの通り(`selection_reason`・`runner_up`・`rejected`・`excluded_summary` 等への言い換え不可):

```json
{
  "schema_version": 1,
  "date": "2026-07-02",
  "top5": [
    {
      "rank": 1,
      "id": "c01",
      "field": "security",
      "title": "候補と同じタイトル",
      "url": "候補と同じURL",
      "published_at": "候補と同じ値",
      "slug": "openssl-3-4-2-critical-cve",
      "scores": { "impact": 5, "urgency": 4, "novelty": 3, "reach": 5 },
      "total_score": 17,
      "hype_discount_applied": false,
      "reason": "impactとreachが最高評価。〜(日本のSEにとっての実務的意味を1文以上)",
      "article_angle": "解説記事の切り口(1文)"
    }
  ],
  "runners_up": [
    {
      "id": "c07",
      "title": "候補と同じタイトル",
      "scores": { "impact": 3, "urgency": 2, "novelty": 4, "reach": 3 },
      "total_score": 12,
      "hype_discount_applied": false,
      "reason": "…",
      "revisit_condition": "どうなったら再浮上させるか"
    }
  ],
  "excluded": [
    {
      "id": "c05",
      "scores": { "impact": 2, "urgency": 1, "novelty": 2, "reach": 2 },
      "total_score": 7,
      "hype_discount_applied": false,
      "reason": "選外の根拠のみ(後段への指示・活用案は書かない)"
    }
  ],
  "validation": {
    "all_ids_accounted": true,
    "keys_match_schema": true,
    "diversity_ok": true,
    "security_override_count": 1,
    "top5_count": 5,
    "notes": "機械検証の方法と例外事項をここに書く"
  }
}
```

- `published_at`: 候補と同じ値をそのまま渡す(後段の記事の「原文公開日」の供給源)。
- `slug`: 英小文字・数字・ハイフンのみ、3〜6トークン(ハイフン区切りで数える)。タイトル先頭から順に「固有名詞 → バージョン → 中心トピック語」を採り、**タイトルに現れない語(critical 等の修飾・評価語)を追加しない**(バージョン番号は含めてよい。組織名・国名は含めない)。例: `typescript-6-beta`。**top5 内で一意であること。** slug の同一性が要求されるのは同一実行内のみ(後段は同じ実行の ranking JSON だけを読むため、別の実行が同じ候補に別の slug を生成しても問題ない)。
- `scores`・`total_score`・`hype_discount_applied` は top5 / runners_up / excluded の全項目に必須(採点の監査可能性のため)。
- `reason`: 「どの軸が高評価か」+「日本のSEにとっての実務的意味」を各1文以上。
- `article_angle`: 全top5項目に必須。後段の記事執筆が切り口として使う。

## 出力前セルフチェック(機械検証)

以下をスクリプト(python等)で機械的に検証し、使った方法を validation.notes に記録してから保存する:
1. 入力の全候補 id が top5 / runners_up / excluded のいずれか一箇所に出現する(all_ids_accounted)
2. キー名が上記スキーマと完全一致している(keys_match_schema)
3. 全項目で total_score = 4軸の合計になっている
4. 分野バランス制約を満たしている(diversity_ok。セキュリティ優先規則の適用件数は security_override_count に記録)
5. top5 の slug が一意である
