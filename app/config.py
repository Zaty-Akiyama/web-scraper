import os
from dataclasses import dataclass
from pathlib import Path

def _get_float(name: str, default: float) -> float:
    v = os.getenv(name)
    if v is None or v.strip() == "":
        return default
    try:
        return float(v)
    except ValueError:
        return default

def _get_int(name: str, default: int) -> int:
    v = os.getenv(name)
    if v is None or v.strip() == "":
        return default
    try:
        return int(v)
    except ValueError:
        return default

@dataclass
class CrawlConfig:
    # ネットワーク
    timeout_sec: float = 10.0
    delay_sec: float = 1.2
    jitter_sec: float = 0.6
    max_retries: int = 2

    # UA
    user_agent: str = "LinkCollector/1.0"

@dataclass
class AppConfig:
    db_path: Path
    out_dir: Path
    crawl: CrawlConfig

    # discover制限
    discover_max_pages: int = 3000
    discover_max_depth: int = 8

def load_dotenv_if_exists(dotenv_path: str = ".env") -> None:
    p = Path(dotenv_path)
    if not p.exists():
        return

    for line in p.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if "=" not in s:
            continue
        k, v = s.split("=", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        if k and (os.getenv(k) is None):
            os.environ[k] = v

def load_config() -> AppConfig:
    load_dotenv_if_exists(".env")

    db_path = Path(os.getenv("SCRAPER_DB_PATH", "data/scraper.sqlite3"))
    out_dir = Path(os.getenv("SCRAPER_OUT_DIR", "out"))

    crawl = CrawlConfig(
        timeout_sec=_get_float("SCRAPER_TIMEOUT_SEC", 10.0),
        delay_sec=_get_float("SCRAPER_DELAY_SEC", 1.2),
        jitter_sec=_get_float("SCRAPER_JITTER_SEC", 0.6),
        max_retries=_get_int("SCRAPER_MAX_RETRIES", 2),
        user_agent=os.getenv(
            "SCRAPER_USER_AGENT",
            "LinkCollector/1.0",
        ),
    )

    return AppConfig(
        db_path=db_path,
        out_dir=out_dir,
        crawl=crawl,
        discover_max_pages=_get_int("SCRAPER_DISCOVER_MAX_PAGES", 3000),
        discover_max_depth=_get_int("SCRAPER_DISCOVER_MAX_DEPTH", 8),
    )
