# 北海道電源マップ（PoC）

設計書「北海道電源マップ 設計書」の PoC です。**数値はすべてダミー**で、デプロイはしていません。

## できること

- 発電所マップ：電源種別の色と一文字の略称で表示。記号の大きさは出力で変わる
- 電源種別の色：道全体の直近12か月の発電量で順位を付け、上位5種別＋「その他」の6色を当てる（発電量0の種別は「その他」）
- 発電割合：発電所ごとと道全体を月別で表示。発電所単位の実績がないものは「設備容量のみ」、欠落月は「未確定」
- 調達ルート：国→港→発電所の線を、実データ（実線）・推定（破線）・未確定（灰色の細線）で描き分ける。選んだルートは `accent` 色
- 出典欄：出典名・対象期間・取得日を画面下に常時表示
- 広告枠：右パネルの下に空の枠だけを置く

## 構成

| ファイル | 役割 |
|---|---|
| `scripts/make_sample.py` | ダミーデータを `data/*.json` に書き出す |
| `scripts/build_data.py` | 検証・確度計算・色の順位付けをして `site/data/power-map.json` を作る。`roll_window()` は月次更新の「最新月を足して最古月を消す」処理 |
| `site/index.html` | 表示ページ（Leaflet） |
| `wrangler.toml` | Cloudflare Workers の静的アセット設定（未デプロイ） |
| `tests/test_power_map.py` | pytest |

## 動かし方

```sh
python power-map/scripts/make_sample.py
python power-map/scripts/build_data.py        # --check で検証だけ
python -m http.server -d power-map/site 8000  # http://localhost:8000
python -m pytest -q power-map/tests
```

## 本番前に残っていること

- 地図タイル：開発中は OSM 公式タイルを使っている。広告つきの本番では第三者タイルか自前配信に替える
- 各出典の取込処理（広域機関・電力調査統計・港湾統計・貿易統計）と、その利用条件の確認
- 月次更新の GitHub Actions と、Workers へのデプロイ
