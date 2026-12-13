<p align="center">
  <img src="assets/logo.png" width="160" alt="devin-pstack — the poteto otter">
</p>

<h1 align="center">devin-pstack</h1>

<p align="center">
  <b>Lauren Tan の <a href="https://github.com/cursor/plugins/tree/main/pstack">pstack</a> エンジニアリングスキルを <a href="https://devin.ai">Devin</a> 向けに再導出。</b><br>
  <sub>一度インストールすれば、すべての Devin セッションが彼女のスタイルで動く: 熟慮されたサブエージェント運用、スロップのない文章、検証済みの主張。</sub>
</p>

<p align="center">
  <a href="https://github.com/Till3005/devin-pstack/releases"><img src="https://img.shields.io/github/v/release/Till3005/devin-pstack?display_name=tag&color=24292e" alt="release"></a>
  <a href="https://github.com/Till3005/devin-pstack/actions/workflows/validate.yml"><img src="https://img.shields.io/github/actions/workflow/status/Till3005/devin-pstack/validate.yml?branch=main&label=validate" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue" alt="MIT license"></a>
</p>

<p align="center">
  <a href="CHANGELOG.md">Changelog</a> ·
  <a href="docs/harness/verification-matrix.md">Verification matrix</a>
</p>

<p align="center">
  <i>非公式のコミュニティ移植です — Cognition および Cursor とは無関係です。</i><br>
  <i>この日本語版は v1.7.0 時点の <a href="README.md">README.md</a>(英語版・正本)に対応しています。英語版が先に更新された場合、日本語版は一時的に古くなることがあります。</i>
</p>

---

## これは何ですか?

[pstack](https://github.com/cursor/plugins/tree/main/pstack) は Lauren Tan ([@poteto](https://github.com/poteto)) が公開している Cursor 向けエージェントスキル集です — 彼女の働き方をエンコードした 60 のスキル: ファンアウトするサブエージェント、敵対的レビュー、スロップ除去、「動くことを証明せよ」の検証、そして名前付きのエンジニアリング原則群。

**devin-pstack は単なる置き換え移植ではありません。** Cloud セッションではクラウドネイティブのツールをそのまま使います。Devin Desktop では**フルローカル**システムです: ワークツリー分離によるサブエージェントのファンアウト、無人・夜間実行のための launchd スケジュール済みヘッドレスセッション、Docker/seatbelt による分離、gh 駆動の PR ループ、ローカルセッションの想起 — クラウド依存なしで。`blocked` は物理的に不可能なもの(クラムシェル状態での実行、Windows プラットフォームカバレッジ)とクラウド常駐リソース(クラウドセッション履歴、クラウドエージェントモード)にだけ予約されています。これらはクラウドセッション自身にしか到達できません。

## ここから始める

- **devin-pstack は初めてですか?** [5 分クイックスタート](docs/quickstart.md) — インストールし、動作を証明し、自分のセッションでガードレールが発火するのを見られます。
- **上流 pstack や Cursor から来ましたか?** [適応の違い](docs/adaptation-differences.md) — 何が変わらないか、Devin が何を加えるか、基盤の代償は何か。
- **全体のスタイルを学びたいですか?** [10 章ガイド](docs/guide/README.md)。**タスクの途中で迷いましたか?** 任意のセッションで `/poteto-help` と打ってください。

## なぜ Devin 上で pstack を回すのか?

Devin はこれらのスキルに、Cursor では持ち得なかった能力を与えます:

| 能力 | Devin 上の devin-pstack | 上流 Cursor の形 |
|---|---|---|
| 同一マシンのインナーループ | `run_subagent` ワーカーが Desktop 内で探索・編集・検証・ローカル UI 操作を行う | 共有ワークスペースのサブエージェント |
| 分離 | デフォルトでワークツリー。より強い分離が要るときは seatbelt サンドボックスか Docker コンテナ | 手動のワークツリー管理 |
| クロスプラットフォーム検証 | `fleet` が macOS ネイティブと Docker 内 Linux レーンをカバー。Windows は明示されたカバレッジギャップ | 単一マシンのみ |
| PR 監視 | セッション内の対話的 `gh` ループ、または launchd インストール済みウォッチャーがヘッドレスにセッションを再開して無人でマージまで駆動 | `watch-pr` ポーリングスクリプト |
| レビュートリアージ | `gh api` レビューコメント + ローカルトリアージループ | Bugbot スクレイピングヒューリスティクス |
| 長時間稼働 | launchd LaunchAgents が `caffeinate devin -r <session> -p` をヘッドレスに実行 — Mac が起きている間の夜間オートパイロット用に構築。ライブの夜間実行はいまだ未証明 | `/loop` タイマープロンプト |
| ローカル想起 | 読み取り専用 Desktop セッションデータベースアダプタ、スキーマプローブ済み・ワークスペーススコープ | トランスクリプトの glob 検索 |

完全な適応テーブルは [`docs/harness/devin.md`](docs/harness/devin.md) を参照してください。

## インストール

利用する環境を選んでください。どの経路もインストール後はゼロ設定です: スキルは裸のスラッシュコマンド(`/swarm`、`/poteto-mode` など)として現れ、接続すべきものは何もありません。

| 環境 | インストール | 補足 |
| --- | --- | --- |
| **Devin Desktop** | クローンから `bash scripts/install_local.sh`、または Devin にこう伝える: `install the plugin from github.com/Till3005/devin-pstack` | スクリプトはスキル + サブエージェントプロファイルを Devin のユーザースキャンパスにシンボリックリンクします — CLI 認証不要、編集は即時反映。プラグイン経路は GitHub からアカウントレベルでインストールします。 |
| **Devin CLI** | 同じく `bash scripts/install_local.sh` | 同じスキャンパスが CLI セッションにも使われます。セッションの実行自体には CLI 認証が要りますが、スキルのインストールには要りません。 |
| **Devin Cloud** | webapp で `github.com/Till3005/devin-pstack` からプラグインを追加 | Cloud セッションはマネージドプラグインを読み込みます。クラウドネイティブレーンの挙動は上流セマンティクス不変です。 |
| **Webapp** | Cloud と同じ — アカウントプラグインの管理場所こそが webapp | ワンクリック、組織またはアカウントスコープ。 |

ローカルインストールの検証: `devin skills list | grep swarm` と `bash scripts/install_local.sh --status`。


## クイックスタート

| あなたの発言 | 起きること |
|---|---|
| `/poteto-mode ship this` | shipping プレイブックが走る: ドラフトなしの PR、CI 監視、レビュートリアージ |
| `/swarm refactor the auth layer` | 能力に応じてローカルまたはクラウドのワーカーを選び、回収して 1 つのレポートを返す |
| `/interrogate this design` | その設計に踏み切る前に多角度の敵対的レビュー |
| `/deslop` | diff からエージェントのスロップ(死んだコメント、言い逃れの文章、無駄な書き換え)を除去 |
| "babysit PR 123" | babysit プレイブック(`/poteto-mode` 内): 対話中のターンでは gh ポーリング、無人では launchd 監視 |
| `/ketchup` | 最後に見てから何が変わったかを平易な言葉で要約 |

## スティッキールーティング

リポジトリルートの `hooks.json` は、小さなコマンドフック(`scripts/hooks/pstack-routing.mjs`、依存ゼロの Node)を `UserPromptSubmit`、`PostCompaction`、`SessionStart` に登録します。これは `/poteto-mode` をスティッキーにします: 一度実行すれば — `/poteto-mode` でも `/devin-pstack:poteto-mode` でも、どちらのインストールレイアウトでも動きます — フックは後続の実質的なターンごとに、またコンテキスト圧縮の後に「poteto-mode is active」という短いリマインダーを再注入し、モードが静かに脱落せず生き残るようにします。

- **オプトアウト**は `/poteto-mode off`(または "stop poteto-mode")で — 再度実行するまでルーティングはオフのままです。雑談ターン("thanks"、"ok")は再注入をトリガーしません。
- **トークンに言及するだけで有効化されます:** 有効化はプロンプト内のリテラルな `/poteto-mode` トークンをキーにするので、コマンド*について*尋ねる("should I use /poteto-mode here?")だけでもルーティングがオンになり — `off` に言及すればオプトアウトになります。再有効化するには再び実行してください。これは意図的に単純なセマンティクスであり、読心術ではありません。
- **状態**は、ランタイムが提供する場合は `$PLUGIN_DATA/sessions` に、さもなければ `~/.local/share/devin/devin-pstack/sessions`(Windows では `%APPDATA%\devin\devin-pstack\sessions`)に置かれます: セッションごとにハッシュ化された mode-0600 のファイルが 1 つ、30 日の TTL クリーンアップ付き。
- **設定または無効化**は `~/.config/devin/devin-pstack.json` で: `{"version": 1, "routingMode": "manual-sticky"}`(デフォルト)、`"auto"`(エンジニアリング系だけでなく、あらゆる非自明なプロンプトで自動有効化)、または `"off"`(フックは何も出力しません)。
- **注意点:** プラグインフックはベストエフォートでフェイルオープンです — フックがエラーになれば、セッションは再注入なしで続行するだけなので、厳密なガードレールとしては依存しないでください。ランタイムプローブ(`scripts/check_devin_runtime.py`)はローカル検証のたびにインストール済み Devin ドキュメントと照合してフック契約を検証します。追跡中の未解決項目が 1 つあります: ドキュメントは `additionalContext` 注入を `UserPromptSubmit`/`SessionStart`/`PostToolUse` に限定して列挙しており `PostCompaction` を載せていないため、圧縮後の再注入はランタイムに落とされる可能性があります — もし落とされても、モードは次の実質的なプロンプトで再有効化されます(その経路はドキュメント化された挙動です)。遅れても最大 1 ターンです。

## リポガード(オプトイン)

`hooks.json` は `scripts/hooks/pstack-guard.mjs` を `PreToolUse`(シェルツール)と `Stop` にも登録します。プラグインフックはプラグインがインストールされた全セッションで発火するため、作業対象のリポジトリが `.devin/pstack-guard.json` でオプトインしない限り、このフックは**無条件のパススルー** — exit 0、出力なし — です:

```json
{
  "version": 1,
  "verify": "python3 scripts/validate_plugin.py && python3 -m unittest discover -s tests",
  "guardCommit": true,
  "stopReminder": true,
  "verifyTimeoutSeconds": 120
}
```

- **`guardCommit`** は `exec` または `write_to_process` 経由で試みられたあらゆる `git commit` の前に、リポジトリルートで `verify` を実行します。失敗またはタイムアウトした verify はコミットをブロックし、出力末尾をエージェントに渡します。パスは無音です。このリポジトリは上記の設定をドッグフードしています — ここでは実測約 4.5 秒です。`verify` は高速に保ってください。さもないとコミット経路に響きます。
- **`stopReminder`** は、オプトイン済みリポジトリでエージェントが未コミットの変更を残して停止したとき、ベストエフォートの `additionalContext` リマインダーを発行します。停止をブロックすることは決してありません: ドキュメントはブロッキング Stop フックがエージェントをループさせ得ると警告しており、フェイルオープンのリマインダーはリスクなしに同じ情報を運びます。ドキュメントは `additionalContext` を `UserPromptSubmit`/`SessionStart`/`PostToolUse` には列挙しますが `Stop` には列挙していないため、リマインダーは助言的(アドバイザリ)なものとして扱ってください — ランタイムが落としても何も壊れません。
- **スコーピング:** 設定ファイルの探索はプロジェクトディレクトリから最初の `.devin/pstack-guard.json` まで上方向に辿り、`.git` 境界を越えません — 親リポジトリの設定がネストされたリポジトリに漏れることはなく、ファイルのないリポジトリには何も見えません。
- **マッチング:** `git commit` は部分文字列ではなくシェルコマンドセグメントとして検出されます — `echo "git commit"` は通過し、`git -C x commit`、`sudo git commit`、`sh -c "git commit"` は捕捉されます。エイリアス(`git ci`)、ヘルパースクリプト、オプション付きラッパー(`xargs`、`nice`)は検出されません — これは通常のコミット経路をゲートするものであって、サンドボックスではありません。
- **ルーティングフックと同じフェイルオープンの注意点:** 内部エラーはすべて静かに exit 0 します。これは正直な作業のためのガードレールであって、セキュリティ境界ではありません。

## シークレット秘匿化(デフォルトでオン)

`hooks.json` は `scripts/hooks/pstack-redact.mjs` を、外部由来のテキストを表面化するツール(`read`、`exec`、`get_output`、`write_to_process`、`notebook_read`、`grep`、`webfetch`、`mcp_read_resource`、`mcp_call_tool`、`mcp__*`)の `PostToolUse` に登録します。ツール結果に高確信度のシークレット形状が含まれるとき、フックは `hookSpecificOutput.updatedToolOutput` を発行します — ランタイムはモデルが読む前に結果を置き換えるため、シークレットはコンテキスト、トランスクリプト、下流のツール呼び出しに決して入りません。モデルには値があった場所に `KEY=[redacted by devin-pstack]` と見えます。

- **捕捉するもの:** PEM 秘密鍵ブロック、AWS `AKIA`/`ASIA` キー ID、GitHub/GitLab/Slack/Google/Stripe/OpenAI/Anthropic/age/npm/PyPI トークン、JWT、`Authorization: Bearer|Basic` ヘッダー、そしてクレデンシャルを名乗るキー(`SECRET|TOKEN|PASSWORD|CREDENTIAL|*_key` 複合、camelCase を含む)への `KEY=value`/`key: "value"` 代入。汎用の長い base64/hex 値は、クレデンシャルらしいファイルコンテキスト(`.env`、`*.pem`、`~/.aws/*`、`~/.ssh/*` など)の内部でのみカウントされます。
- **意図的に再現率より適合率:** コードに見える値(`process.env.X`、`computeFallback()`)、プレースホルダー(`your-secret-here`)、パス、URL、公開鍵、短い値や単一アルファベットの値は通過します。見逃したシークレットはフック以前の現状維持ですが、誤検出はモデルが必要としたコンテンツを破損させます。`tests/test_pstack_redact.py` のネガティブコーパスは、現実的なソース・設定・文章に対して誤検出率をゼロに保っています。1MB の非シークレット結果のスキャンは実測約 15ms です。
- **オプトアウト**はルーティングと同じユーザー設定 `~/.config/devin/devin-pstack.json` で: `{"version": 1, "redaction": false}`(または `"redaction": "off"`)。秘匿化は保護するだけで — 出力をブロックしません — だからデフォルトオンが正しいデフォルトです。
- **同じフェイルオープンの注意点:** 内部エラーは exit 0 し、モデルは秘匿されていない結果を見ます — フックが走らなかった場合と同一です。秘匿カウントはフックの stderr に出ます(`devin-pstack redact: N redaction(s) in <tool> output [pattern=n, …]`)。
- **契約ノート:** `updatedToolOutput` は Devin チェンジログ(`v3000.11.228`、"PostToolUse hooks can replace a tool result before the model reads it")で告知されていますが、ライフサイクルリファレンスページにはまだ載っていません。`tool_response` 形状の置換フォームはランタイム自身の enum(`ClaudeHookSpecificOutput::PostToolUse`)とサードパーティのスパイクによって検証済みです。将来のランタイムがこれを落としても、フックの出力は無害に無視されます。

## 中身

**63 スキル + 2 サブエージェントプロファイル + 25 プレイブック** — スキルは `skills/`、プロファイルは `agents/`、プレイブックは `skills/poteto-mode/playbooks/` — あなたのために何をするかでグループ化:

<details open>
<summary><b>オーケストレーション & ファンアウト</b> — 多数のエージェントを走らせ、答えは 1 つ</summary>

| スキル | すること |
|---|---|
| `poteto-mode` | 旗艦: 彼女のエージェントスタイル — 簡潔、熟慮されたサブエージェント、検証済みの主張。プレイブックランナー |
| `swarm` | N ワーカーを 1 つのタスクに並列投入し、回収して、単一レポート |
| `arena` | N 並列候補、ベースを選び、敗者の最良部を移植 |
| `interrogate` | 計画や diff の敵対的多角度レビュー |
| `automate-me` | あなたの繰り返しの指示を永続的な `-mode` スキルに変える |
| `poteto-help` | 正しいスキル・プレイブック・原則の選び方ガイド |
| `setup-pstack` | 一度きりのクラウドモードとローカルサブエージェントプロファイルのマッピング |

プレイブックは `skills/poteto-mode/playbooks/` 配下: `shipping`、`babysit`、`autopilot-full`、`opening-a-pr`、`bug-fix`、`fleet`、`autonomous-run` など。
</details>

<details>
<summary><b>検証 & レビュー</b> — 主張ではなく証明</summary>

| スキル | すること |
|---|---|
| `control-ui` | 実物の UI — ブラウザ、Electron、web アプリ — をユーザーのように駆動・検証 |
| `control-cli` | CLI と TUI で同じことを: フラグ、終了コード、出力 |
| `deslop` | 出荷前に diff からエージェントのスロップを除去 |
| `unslop` | あらゆる文章から AI 臭さを削る |
| `correct` | エージェントが繰り返すミスを見つけ、それぞれを構造的に不可能にする |
| `no-prose` | エージェント向けの文章を監査し、強制可能なルールをチェックとして実装し、残りをブラインドアブレーションで剪定 |
| `blast-radius` | この変更が diff の外で何を壊し得るか — 証明付きで |
| `benchmark-checklist` | 性能測定を信頼する前に検分する |
| `show-me-your-work` | 無人実行のためのレビュー可能な決定証跡(TSV ログ) |
| `no-comments` | Comment Sicko を召喚。受け入れた指摘を修正し、真の制約をルールとして実装 |
| `create-verification-skill` / `maintain-verification-skill` | プロジェクトローカルな検証スキルを生成し、正直に保つ |
| `create-formal-verification-skill` / `maintain-formal-verification-skill` | 同じことを、バグの代償が最大の場所で形式手法に対して |
| `statechart` | TLA+ モデルまたは Lean 4 証明をチェックし、Mermaid で描画 |
| `tdd` | 要求に応じた規律ある failing-test-first フロー |
| `typescript-best-practices` | .ts/.tsx の読み書き中に適用される TS 標準 |
</details>

<details>
<summary><b>理解 & 説明</b> — 触れているものを知る</summary>

| スキル | すること |
|---|---|
| `how` | X はどう動くか — ウォークスルー、配置、所有 |
| `why` | 設計根拠、退行、ポストモーテム |
| `architect` | コードの前に型・シグネチャ・構造をスケッチ |
| `figure-it-out` | これより適合するスキルのない作業に、監査可能なプレイブックを設計 |
| `recall` | ローカル Desktop 履歴、クラウド履歴、またはその両方から作業コンテキストを再構築 |
| `reflect` | トランスクリプトから永続的な学びを採掘し、それぞれを具体的な編集に振り分け |
| `teach` | 人が実際に理解できるように仕事の全体を説明 |
| `bro` | 直前のメッセージを平易な人間の言葉で言い直し |
| `in-your-own-words` | アライメント確認: 仕事の前にゴールを言い直し |
| `ketchup` / `ketchup-video` | 最後のメッセージ以降の変化をキャッチアップ |
| `technical-writing` | Diátaxis + Google スタイル + STE の重層的写作標準 |
| `sharpen` | タスクを大きくではなく深くし、プロンプトを書き直し |
| `reframe` | あなたが作っているものの専門用語を学び、それらで説明を書き直してもらう |
</details>

<details>
<summary><b>エンジニアリング原則</b> — 24 の名前付き判断</summary>

`attack-the-premise`, `boundary-discipline`, `build-the-lever`, `encode-lessons-in-structure`, `exhaust-the-design-space`, `experience-first`, `explain-the-number`, `fix-root-causes`, `foundational-thinking`, `guard-the-context-window`, `laziness-protocol`, `make-operations-idempotent`, `migrate-callers-then-delete-legacy-apis`, `minimize-reader-load`, `model-the-domain`, `never-block-on-the-human`, `outcome-oriented-execution`, `prove-it-works`, `redesign-from-first-principles`, `separate-before-serializing-shared-state`, `sequence-verifiable-units`, `subtract-before-you-add`, `test-behavior-not-implementation`, `type-system-discipline`.

それぞれは、その判断が適用される瞬間に発火するスキルです — 例えば抽象化を加えたくなったときの `laziness-protocol`、あらゆる測定を信頼する前の `explain-the-number`。
</details>

**エージェント** — ローカルカスタムサブエージェントプロファイルとクラウドプロンプトブリーフ: `agents/poteto-agent.md`、`agents/comment-sicko.md`。

**オートメーション** — `automations/benny/`: `devin_automation_manage` に移植された Slack バグトリアージ + 再現&修正パックで、独自の 3 スキル(`setup-benny`、`triage-issue-reports`、`reproduce-and-fix-issues`)を持ちます。使うには対象リポジトリにパックをコピーしてください。

**ドキュメント** — ここから:

| ドキュメント | 内容 |
|---|---|
| [`docs/quickstart.md`](docs/quickstart.md)([日本語版](docs/quickstart.ja.md)) | 5 分の前门: インストール、動作証明、ガードレールの発火を見る |
| [`docs/adaptation-differences.md`](docs/adaptation-differences.md)([日本語版](docs/adaptation-differences.ja.md)) | 上流 pstack を知っている人へ: レーン、改名、利得、正直な損失 |
| [`docs/guide/01-setup.md`](docs/guide/01-setup.md) … `10-recipes-and-pitfalls.md` | 10 のウォークスルー: セットアップ → poteto-mode → 理解 → 設計 → 構築 → 検証 → 夜間実行 → 原則 → カスタマイズ → レシピ |
| [`docs/harness/devin.md`](docs/harness/devin.md) | レーンモデル、Cursor→Devin マッピング、クラウド/ローカル境界 |
| [`docs/harness/local.md`](docs/harness/local.md) | Desktop セットアップ、プローブ、パーミッション、MCP 接続、トラブルシューティング |
| [`docs/harness/other-harnesses.md`](docs/harness/other-harnesses.md) | 他のエージェントでこれらのアイデアを回すためのノート |
| [`docs/harness/local-cloud-capability-matrix.md`](docs/harness/local-cloud-capability-matrix.md) | 各レーンが提供するもの、ライブ検証済み、物理的限界 |
| [`docs/harness/cli-auth.md`](docs/harness/cli-auth.md) | CLI 認証の診断: TUN プロキシの根本原因と実際に有効な修正 |

## 正直な現状報告

- ✅ プラグインマニフェスト、スキルフロントマター、エージェントフロントマター、内部マークダウンリンク、実行ルーターデータ、クラウド参照ルーティングは `scripts/validate_plugin.py` で検証されています。
- ✅ ユニットテストは実行ルーターとローカルセッションメモリアダプタをカバーしています。CI はすべてのプッシュとプルリクエストでそれらを実行します。
- ✅ ローカルセッションアダプタは実物の Desktop `sessions.db` スキーマに対してスモークテスト済みで、要求されたワークスペース内に留まりました。
- ✅ セッション内ファンアウトはライブでスモークテスト済み: 読み取り専用サブエージェントが Desktop セッション内でプラグイン構造をゼロセットアップでエンドツーエンド検証しました。
- ✅ スティッキールーティングフックは機械的に(出荷された `.mjs` に対して完全な状態機械で)、かつライブで検証済みです: 実際のランタイムセッションでフックはドキュメント化された stdin 形状で SessionStart/UserPromptSubmit に発火し、有効化は `$PLUGIN_DATA/sessions` 配下に sha256 セッション名の状態ファイルを書き、注入はセッションに到達します — 自然な文章での言及によって有効化された 1 つの自然な対話セッションを含みます。PostCompaction 注入は唯一のドキュメント化された未知のままです(ユニットカバー済み、ドキュメント未検証)。
- ✅ リポガードフックは機械的に(探索、マッチング精度、ブロック/パス/パススルー、Stop リマインダー、フェイルオープン)、かつライブで検証済みです: 実際のセッションで `git commit` シェル呼び出しが PreToolUse でインターセプトされ、設定された verify が走り、その失敗がコミットをブロックし(コミットは作成されず)、エージェントがブロック理由を伝えました。
- ✅ 秘匿化フックは機械的に(契約ラウンドトリップ、パターンごとの精度、コンテキストゲーティング、オプトアウト、フェイルオープン、制限時間内スキャン)、かつライブで検証済みです: 実際のセッションでファイル読み取りツール結果内の AWS 形式シークレットがモデルに届く前に置き換えられ — 平文はトランスクリプトに一度も入らず、エージェントはそれを復唱できませんでした。
- ⚠️ launchd スケジューラは実装・プローブ済みですが、まだライブの夜間ジョブを実行していません。CLI 認証は一度きりの有効化前提条件であり、無人モードはそれなしでもグレースフルに機能低下します。
- ⚠️ バックグラウンドサブエージェントのパーミッション挙動は Devin ドキュメントから文書化されていますが、各インストールでライブのフォアグラウンド/バックグラウンドマトリクスがまだ必要です。
- ⚠️ `benny` オートメーションパックは文書化・レーンゲート済みですが、まだライブの Slack トリガーを実行していません。

## リポジトリレイアウト

```text
.devin-plugin/plugin.json   # Native Devin plugin manifest
plugin.json                 # Agent Plugins compatibility manifest
hooks.json                  # Sticky routing + opt-in repo guard + secret redaction (lifecycle hooks)
scripts/hooks/              # pstack-routing.mjs, pstack-guard.mjs, pstack-redact.mjs — dependency-free Node hooks
scripts/local_schedule.py     # launchd durability layer for unattended local runs
scripts/                    # Probes, validator, router, local session adapter
tests/                      # stdlib unit tests
skills/                     # 63 skills (poteto-mode, swarm, principles, ...)
  poteto-mode/playbooks/    # shipping, babysit, autopilot, fleet, ...
agents/                     # poteto-agent, comment-sicko
automations/benny/          # Slack triage + reproduce-and-fix automation pack
assets/logo.png             # otter eating a sweet potato
docs/guide/                 # 10-part walkthrough
docs/harness/               # adaptation tables + verification matrix
```

## FAQ

**これは公式ですか?** いいえ。コミュニティ移植で、上流と同じ MIT ライセンスです。Cognition および Cursor とは無関係です。

**上流に追従しますか?** pstack は Lauren の生きたスキルセットです — 上流の変更は自動では流れてきません。取り込んでほしい上流の diff を添えて issue(または PR)を立ててください。

**web/CLI の Devin でも動きますか、Desktop だけですか?** はい、動きます。Cloud セッションはクラウドネイティブのツールをそのまま使います。Desktop/CLI のローカルセッションは完全に自己完結です: ファンアウト、無人実行、PR 監視、オートメーション、分離、想起はすべてクラウド依存なしでローカルに走ります。ブロックされるケースは物理的なもの(クラムシェル状態での実行、Windows プラットフォームカバレッジ)かクラウド常駐のもの(クラウド履歴、クラウドエージェントモード)です。

## コントリビューション

Issue と PR は歓迎です — 特に: 上流ドリフトの移植、さらなる Devin ネイティブプレイブック、あなたが使うプラットフォームでの検証レポート。ローカルゲートとコミット規約は [CONTRIBUTING.md](CONTRIBUTING.md) を参照してください。

## クレジット

- **Lauren Tan ([@poteto](https://github.com/poteto))** — pstack、スキル、スタイル、そしてさつまいもを食べる生き物のコンセプト。[上流リポジトリ](https://github.com/cursor/plugins/tree/main/pstack)。
- Devin 移植: [@Till3005](https://github.com/Till3005)。

## ライセンス

[MIT](LICENSE) — 上流と同じ。Copyright (c) 2026 Lauren Tan。
