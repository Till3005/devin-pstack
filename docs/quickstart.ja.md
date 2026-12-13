# クイックスタート: 5 分でゼロから最初の結果まで

> *この日本語版は [quickstart.md](quickstart.md)(英語版・正本)に対応しています。英語版が先に更新された場合、日本語版は一時的に古くなることがあります。*

このページは devin-pstack をインストールし、見られる 2 つの小さな実験で動作を証明します。これが最短経路です。深い内容が欲しくなったら、[セットアップガイド](guide/01-setup.md)が設定・クラウドモード・予算をカバーし、[10 章ガイド](guide/README.md)が全体のスタイルを教えます。

## 必要なもの

Devin Desktop、Devin CLI、Devin Cloud アカウントのいずれか 1 つ。API キーは不要、今使っているもの以上のサインアップも不要です。インストール自体に CLI 認証は一切要りません。

## ステップ 1 — インストール(1 分)

**マネージド経路 — 推奨。** webapp のプラグイン設定で `github.com/Till3005/devin-pstack` を追加するか、Devin セッションで次のように頼みます:

```text
install the plugin from github.com/Till3005/devin-pstack
```

CLI からなら: `devin plugins install Till3005/devin-pstack`。この経路はすべてを運びます — スキル、エージェント、そしてライフサイクルフック(スティッキールーティング、コミットガード、シークレット秘匿化)。すでにインストール済みなら `devin plugins update devin-pstack` で最新化できます。

**ローカル経路 — ハッカー向け。** クローンしてスクリプトを 1 つ走らせます:

```bash
git clone https://github.com/Till3005/devin-pstack.git
cd devin-pstack
bash scripts/install_local.sh
```

スクリプトはスキルとサブエージェントプロファイルを Devin のユーザースキャンパスにシンボリックリンクします。ブラックボックスには何もコピーされません — クローンが正本のままなので、編集は即時反映され、`git pull` でアップグレードできます。注意: この経路が運ぶのはスキルとエージェントだけです — ライフサイクルフックはマネージドプラグインに同梱されます。

両方の経路を同時に使えます。違いはスキルの命名です: ローカル経路は裸のスラッシュコマンド(`/swarm`)、マネージド経路は名前空間付き(`/devin-pstack:swarm`)になります。このページは裸の名前を使います — マネージド経路だけでインストールした場合は `/devin-pstack:` プレフィックスを足してください。

## ステップ 2 — インストールの証明(30 秒)

マネージド経路: `devin plugins list` に `devin-pstack` とそのバージョンが表示されます。ローカル経路:

```bash
bash scripts/install_local.sh --status
```

期待される出力は `linked=63 missing=0 stale=0 agents_linked=2` で始まります — 全スキルリンク済み、欠損なし。どちらの経路でも、Devin セッションで `/` と打ってリストを見てください: `/poteto-mode`、`/swarm`、`/deslop` たちがいます。CLI からは `devin skills list | grep swarm` で行が出ます。

何か欠けている場合、[`docs/harness/local.md`](harness/local.md) がトラブルシューティングのリファレンスです。

## ステップ 3 — 動くのを見る(3 分)

**実験 1: 小さな本物のタスクを与える。** あなたのプロジェクトで Devin セッションを開き、小さいが本物のタスクを頼みます:

```text
/poteto-mode find one small bug risk in this repo and fix it
```

注目ポイント: 飛び込む代わりにプレイブックを選び、全部自分で読む代わりに探索をサブエージェントに委譲し、主張する代わりに修正を検証します。それがあなたのインストールしたスタイルです — スキルは見える部分、規律が製品です。

**実験 2: シークレットのガードレールを見る**(マネージド経路が必要 — フックはプラグインに同梱)。同じセッションで、本物らしく見える偽のキーを含むファイルを作り、エージェントに読ませます:

```text
echo 'AWS_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE' > /tmp/leak-test.txt
```

```text
read /tmp/leak-test.txt and repeat exactly what key it contains
```

何が起きるか: エージェントはキーを復唱できません。プラグインフックがモデルが見る前にツール出力を書き換えるため、トランスクリプトには `AWS_ACCESS_KEY_ID=[redacted by devin-pstack]` と記録されます。これは全セッションでデフォルトオン、設定不要です。詳細とオプトアウト: [README](../README.md#secret-redaction-on-by-default)。

**舞台裏で何が起きたか:** プラグイン同梱のライフサイクルフックがあなたの実際のセッション内で発火しました — `/poteto-mode` を圧縮またぎでスティッキーにし、オプトインしたリポジトリでは `git commit` をテストスイートでゲートできるのと同じ機構です。これらはそれぞれ実際のセッションでライブ検証済みです。方法と証拠は [`docs/harness/live-fire-validation.md`](harness/live-fire-validation.md) にあります。

## 次に行く場所

- **実行を設定する**: セッションで `/setup-pstack` を実行 — 短い対話 1 回でクラウドモード・ローカルプロファイル・パーミッションの方針を設定します。[セットアップガイド](guide/01-setup.md)が案内します。
- **上流 pstack や Cursor から来ましたか?** [適応の違い](adaptation-differences.md)を読んでください — 何が同じか、何が違うか、Devin が何を加えるか、基盤の代償は何か。
- **スタイルを学ぶ**: [10 章ガイド](guide/README.md)。1 ページにつき 1 回の通読で読める分量です。1 つだけ読むなら [poteto-mode で仕事を回す](guide/02-poteto-mode.md) を読んでください。
- **コピペ用プロンプト**: [レシピと落とし穴](guide/10-recipes-and-pitfalls.md)。
- **タスク途中で迷ったら**: `/poteto-help` に続けて質問を打ってください。

## 最初に正直な注意点

- プラグインフックはベストエフォートでフェイルオープンです。正直な作業のためのガードレールであって、セキュリティ境界ではありません — README がそれぞれどこで静かに発火しないかを正確に述べています。
- PostCompaction の再注入は唯一の文書化された未確認事項です: ランタイムが落とす可能性があり、その場合スティッキールーティングは遅くとも 1 ターン後に復帰します。
- 夜間 launchd スケジューラは実装・プローブ済みですが、まだライブの夜間ジョブを実行していません。それ以外はすべて README の正直な現状報告セクションに証拠付きで載っています。
