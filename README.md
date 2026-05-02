# 動画解析スキルパック（Video Analysis Skills Pack）

**@bandalgaming TikTokアカウント研究用 スキルセット**

セキュリティチェック済み（2026-05-03）

## 収録スキル一覧（12スキル）

| スキル名 | 用途 |
|---|---|
| `video-generator` | AI動画生成ワークフロー（クリップ設計・キーフレーム・BGM） |
| `tiktok-video-analyzer` | TikTok動画の軽量解析（フック・構成・エンゲージメント要因） |
| `creator-analysis` | クリエイターのプロフィール・コンテンツパターン・コラボ適性評価 |
| `ugc-hook-analyzer` | UGCオープニングのリテンション診断・フック改善案生成 |
| `short-video-hook-lab` | TikTok/Reels/Shorts向け高リテンションフック12案生成 |
| `audio-to-text-caption` | 動画音声→クリーンテキスト文字起こし・キャプション化 |
| `video-thumbnail-generator` | 動画フレームからサムネイル候補を抽出・評価 |
| `cross-platform-recut-planner` | 1本の動画をTikTok/Reels/Shorts向けに再編集プラン化 |
| `tiktok-growth` | TikTokアカウント成長戦略 |
| `creator-performance-audit` | クリエイターのパフォーマンス監査・改善提案 |
| `ugc-brief-to-script-engine` | UGCブリーフからスクリプトパック生成 |
| `pexels-video-selector` | Pexels APIで最適なストック動画を選定 |

## セキュリティチェック結果

- チェックファイル総数: 25ファイル
- 検出された問題: 6件（**全て誤検知・安全確認済み**）

### 誤検知の詳細

**tiktok-video-analyzer / SKILL.md（L45）**
- 内容: `https://chromewebstore.google.com/detail/creatop-free-tiktok-video/...`
- 判定: **安全** — Google Chrome Web Storeの公式URLへのリンク。外部ツールの参照リンクであり、コード実行や通信は行わない。

**pexels-video-selector / references/api_reference.md（L32-34）**
- 内容: `https://api.pexels.com/v1/videos/...`
- 判定: **安全** — Pexels公式APIのドキュメント記述。悪意ある通信なし。

**pexels-video-selector / scripts/_shared.py（L23）**
- 内容: `os.getenv("PEXELS_API_KEY", "").strip()`
- 判定: **安全** — 環境変数からAPIキーを読み込む正規の実装。外部送信なし。キーはPexels APIへの認証にのみ使用される。

**pexels-video-selector / scripts/select_pexels_video.py（L21）**
- 内容: `PEXELS_SEARCH_URL = "https://api.pexels.com/v1/videos/search"`
- 判定: **安全** — Pexels公式APIエンドポイントの定数定義。

## 使い方

各スキルの `SKILL.md` を読んでから使用してください。
