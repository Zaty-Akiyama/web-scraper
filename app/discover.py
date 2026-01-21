from __future__ import annotations
from dataclasses import dataclass
from urllib.parse import urlparse
from collections import deque
import re

from .db import DB, now_iso
from .fetcher import Fetcher
from .normalize import normalize_url
from .collect_links import collect_links

SITEMAP_CANDIDATES = (
    "/sitemap.xml",
    "/sitemap_index.xml",
)

def _looks_like_xml(text: str) -> bool:
    return text.lstrip().startswith("<?xml") or "<urlset" in text or "<sitemapindex" in text

def _parse_sitemap_urls(xml_text: str) -> list[str]:
    """
    sitemapの最低限パース（厳密でなくてOK）
    - <loc>...</loc> を拾う
    """
    locs = re.findall(r"<loc>\s*([^<]+)\s*</loc>", xml_text)
    return [x.strip() for x in locs if x.strip()]

@dataclass
class DiscoverResult:
    added_pages: int
    scanned_pages: int
    used_sitemap: bool

def discover_pages(db: DB, fetcher: Fetcher, site_id: int, site_base_url: str, entry_url: str | None, max_pages: int, max_depth: int) -> DiscoverResult:
    """
    sitemapがあれば優先
    無ければentryからクロール洗い出し
    """
    base = normalize_url(site_base_url)
    base_host = urlparse(base).netloc
    discovered_at = now_iso()

    # 1) sitemap探索
    for path in SITEMAP_CANDIDATES:
        sitemap_url = normalize_url(base + path)
        try:
            status, text = fetcher.get_html(sitemap_url)
            if status == 200 and _looks_like_xml(text):
                locs = _parse_sitemap_urls(text)

                added = 0
                for u in locs:
                    nu = normalize_url(u)
                    if urlparse(nu).netloc != base_host:
                        continue
                    if db.add_page_if_not_exists(site_id, nu, discovered_at) is not None:
                        added += 1

                return DiscoverResult(added_pages=added, scanned_pages=0, used_sitemap=True)
        except Exception:
            continue

    # 2) sitemapなし → entryから探索
    start = normalize_url(entry_url or base)
    q = deque([(start, 0, None)])  # (url, depth, source_page_id)
    visited: set[str] = set()
    added_pages = 0
    scanned_pages = 0

    # entry自体を登録
    new_id = db.add_page_if_not_exists(site_id, start, discovered_at)
    if new_id is not None:
        added_pages += 1

    while q and scanned_pages < max_pages:
        url, depth, source_page_id = q.popleft()
        if url in visited:
            continue
        visited.add(url)

        if depth > max_depth:
            continue

        try:
            status, html = fetcher.get_html(url)
            scanned_pages += 1
            if status >= 400:
                continue

            links = collect_links(url, html, base_host)

            for _, _, resolved_url, is_external in links:
                if is_external == 1:
                    continue
                if resolved_url in visited:
                    continue

                added_id = db.add_page_if_not_exists(site_id, resolved_url, discovered_at, source_page_id=None)
                if added_id is not None:
                    added_pages += 1
                    q.append((resolved_url, depth + 1, None))
        except Exception:
            continue

    return DiscoverResult(added_pages=added_pages, scanned_pages=scanned_pages, used_sitemap=False)
