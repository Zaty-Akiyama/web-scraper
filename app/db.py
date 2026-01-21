import sqlite3
from pathlib import Path
from datetime import datetime, timezone

def now_iso() -> str:
    # ISO(UTC)で統一
    return datetime.now(timezone.utc).isoformat()

class DB:
    def __init__(self, db_path: Path):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    def connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(str(self.db_path))
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys = ON;")
        return con

    def migrate(self) -> None:
        con = self.connect()
        try:
            con.execute("""
            CREATE TABLE IF NOT EXISTS sites (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                base_url TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """)

            con.execute("""
            CREATE TABLE IF NOT EXISTS pages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                site_id INTEGER NOT NULL,
                url TEXT NOT NULL,
                discovered_at TEXT NOT NULL,
                source_page_id INTEGER NULL,
                status INTEGER NOT NULL DEFAULT 0,
                last_crawled_at TEXT NULL,
                http_status INTEGER NULL,
                error_message TEXT NULL,
                FOREIGN KEY(site_id) REFERENCES sites(id) ON DELETE CASCADE,
                FOREIGN KEY(source_page_id) REFERENCES pages(id) ON DELETE SET NULL,
                UNIQUE(site_id, url)
            );
            """)

            con.execute("""
            CREATE TABLE IF NOT EXISTS links (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                page_id INTEGER NOT NULL,
                link_text TEXT NOT NULL,
                href TEXT NOT NULL,
                resolved_url TEXT NOT NULL,
                is_external INTEGER NOT NULL,
                first_seen_at TEXT NOT NULL,
                FOREIGN KEY(page_id) REFERENCES pages(id) ON DELETE CASCADE,
                UNIQUE(page_id, resolved_url, link_text)
            );
            """)

            con.commit()
        finally:
            con.close()

    def get_or_create_site(self, base_url: str) -> int:
        con = self.connect()
        try:
            row = con.execute("SELECT id FROM sites WHERE base_url = ?", (base_url,)).fetchone()
            if row:
                return int(row["id"])

            now = now_iso()
            cur = con.execute(
                "INSERT INTO sites (base_url, created_at, updated_at) VALUES (?, ?, ?)",
                (base_url, now, now),
            )
            con.commit()
            return int(cur.lastrowid)
        finally:
            con.close()

    def add_page_if_not_exists(self, site_id: int, url: str, discovered_at: str, source_page_id: int | None = None) -> int | None:
        con = self.connect()
        try:
            row = con.execute("SELECT id FROM pages WHERE site_id=? AND url=?", (site_id, url)).fetchone()
            if row:
                return None

            cur = con.execute(
                "INSERT INTO pages (site_id, url, discovered_at, source_page_id, status) VALUES (?, ?, ?, ?, 0)",
                (site_id, url, discovered_at, source_page_id),
            )
            con.commit()
            return int(cur.lastrowid)
        finally:
            con.close()

    def list_pages_for_collect(self, site_id: int, mode: str) -> list[sqlite3.Row]:
        """
        mode:
          - "default": status=0
          - "recrawl": status IN (0,1)
          - "all": status IN (0,1,9)
        """
        con = self.connect()
        try:
            if mode == "all":
                rows = con.execute("SELECT * FROM pages WHERE site_id=? ORDER BY id ASC", (site_id,)).fetchall()
            elif mode == "recrawl":
                rows = con.execute("SELECT * FROM pages WHERE site_id=? AND status IN (0,1) ORDER BY id ASC", (site_id,)).fetchall()
            else:
                rows = con.execute("SELECT * FROM pages WHERE site_id=? AND status=0 ORDER BY id ASC", (site_id,)).fetchall()
            return rows
        finally:
            con.close()

    def update_page_crawl_result(self, page_id: int, status: int, http_status: int | None, error_message: str | None) -> None:
        con = self.connect()
        try:
            con.execute(
                """
                UPDATE pages
                SET status=?, http_status=?, error_message=?, last_crawled_at=?
                WHERE id=?
                """,
                (status, http_status, error_message, now_iso(), page_id),
            )
            con.commit()
        finally:
            con.close()

    def upsert_link_first_seen_only(self, page_id: int, link_text: str, href: str, resolved_url: str, is_external: int, first_seen_at: str) -> bool:
        """
        既存なら first_seen_at を更新しない（要件）
        戻り値: True=新規追加, False=既存
        """
        con = self.connect()
        try:
            row = con.execute(
                "SELECT id FROM links WHERE page_id=? AND resolved_url=? AND link_text=?",
                (page_id, resolved_url, link_text),
            ).fetchone()
            if row:
                return False

            con.execute(
                """
                INSERT INTO links (page_id, link_text, href, resolved_url, is_external, first_seen_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (page_id, link_text, href, resolved_url, is_external, first_seen_at),
            )
            con.commit()
            return True
        finally:
            con.close()

    def get_site_pages_and_links(self, site_id: int) -> list[dict]:
        """
        export 用: pages と links をまとめて返す
        """
        con = self.connect()
        try:
            pages = con.execute("SELECT * FROM pages WHERE site_id=? ORDER BY id ASC", (site_id,)).fetchall()
            result: list[dict] = []
            for p in pages:
                links = con.execute("SELECT * FROM links WHERE page_id=? ORDER BY id ASC", (int(p["id"]),)).fetchall()
                result.append({
                    "page": dict(p),
                    "links": [dict(x) for x in links],
                })
            return result
        finally:
            con.close()

def get_site_pages(self, site_id: int) -> list[dict]:
    con = self.connect()
    try:
        rows = con.execute(
            "SELECT * FROM pages WHERE site_id=? ORDER BY id ASC",
            (site_id,),
        ).fetchall()
        return [dict(x) for x in rows]
    finally:
        con.close()