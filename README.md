# 自社サイト用スクレイパー（ページ洗い出し＋ページ毎リンク収集）

## 目的
- サイト内ページの洗い出し（収集日付きでDB保存）
- ページ毎にリンクを収集しDBへ保存
- リンク収集が完了したらEXCELとして出力

## セットアップ
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 環境変数（例）
```bash
export SCRAPER_USER_AGENT='SCRAPER_USER_AGENT=LinkCollector/1.0'
export SCRAPER_DB_PATH='data/scraper.sqlite3'
export SCRAPER_OUT_DIR='out'
```

## ページ洗い出し
```bash
python -m app.cli discover --site https://example.com --entry https://example.com/
```

- sitemap.xml があれば優先して読み込み
- 無ければ entry から内部リンクを探索して pages に登録

## リンク収集（未取得のみ）
```bash
python -m app.cli collect --site https://example.com
```

## リンク収集（再チェック込み）
```bash
python -m app.cli collect --site https://example.com --recrawl
```

## 手動ページ追加
```bash
python -m app.cli add-page --site https://example.com --url https://example.com/special
```

## DB
- SQLite（data/配下）
- out/配下にEXCEL出力
