from __future__ import annotations
import argparse
from typing import List
from urllib.parse import urlparse

from .config import load_config
from .db import DB, now_iso
from .fetcher import Fetcher
from .normalize import normalize_url
from .discover import discover_pages
from .collect_links import collect_links
from .export_excel import export_to_xlsx
from .export_pages_excel import export_pages_to_xlsx
from .export_internal_links_excel import export_internal_links_to_xlsx
from .export_external_links_excel import export_external_links_to_xlsx


def _base_host(base_url: str) -> str:
    return urlparse(base_url).netloc

def cmd_discover(args: argparse.Namespace) -> None:
    cfg = load_config()
    db = DB(cfg.db_path)
    db.migrate()

    site_base = normalize_url(args.site)
    entry = normalize_url(args.entry) if args.entry else None

    site_id = db.get_or_create_site(site_base)
    fetcher = Fetcher(cfg.crawl)

    res = discover_pages(
        db=db,
        fetcher=fetcher,
        site_id=site_id,
        site_base_url=site_base,
        entry_url=entry,
        max_pages=cfg.discover_max_pages,
        max_depth=cfg.discover_max_depth,
    )

    if res.used_sitemap:
        print(f"[discover] sitemap used. added_pages={res.added_pages}")
    else:
        print(f"[discover] crawl used. added_pages={res.added_pages}, scanned_pages={res.scanned_pages}")
    if args.export_pages:
        pages = db.get_site_pages(site_id)
        out_path = export_pages_to_xlsx(cfg.out_dir, site_base, pages)
        print(f"[discover] pages xlsx exported: {out_path}")

def cmd_add_page(args: argparse.Namespace) -> None:
    cfg = load_config()
    db = DB(cfg.db_path)
    db.migrate()

    site_base = normalize_url(args.site)
    url = normalize_url(args.url)

    site_id = db.get_or_create_site(site_base)
    discovered_at = now_iso()

    added_id = db.add_page_if_not_exists(site_id, url, discovered_at)
    if added_id is None:
        print("[add-page] already exists")
    else:
        print(f"[add-page] added page_id={added_id}")

def cmd_collect(args: argparse.Namespace) -> None:
    cfg = load_config()
    db = DB(cfg.db_path)
    db.migrate()

    site_base = normalize_url(args.site)
    site_id = db.get_or_create_site(site_base)

    mode = "default"
    if args.all:
        mode = "all"
    elif args.recrawl:
        mode = "recrawl"

    pages = db.list_pages_for_collect(site_id, mode=mode)
    fetcher = Fetcher(cfg.crawl)

    base_host = _base_host(site_base)
    collected_new_links = 0
    collected_pages = 0

    discovered_at = now_iso()

    for p in pages:
        page_id = int(p["id"])
        page_url = p["url"]

        try:
            status, html = fetcher.get_html(page_url)
            if status >= 400:
                db.update_page_crawl_result(page_id, status=9, http_status=status, error_message=f"http {status}")
                continue

            links = collect_links(page_url, html, base_host)

            for link_text, href, resolved_url, is_external in links:
                is_new = db.upsert_link_first_seen_only(
                    page_id=page_id,
                    link_text=link_text,
                    href=href,
                    resolved_url=resolved_url,
                    is_external=is_external,
                    first_seen_at=discovered_at,
                )
                if is_new:
                    collected_new_links += 1

                # 付随機能：内部リンクならページ洗い出しにも回す（自動追加）
                if is_external == 0:
                    db.add_page_if_not_exists(site_id, resolved_url, discovered_at, source_page_id=page_id)

            db.update_page_crawl_result(page_id, status=1, http_status=status, error_message=None)
            collected_pages += 1
            print(f"[collect] OK page_id={page_id} status={status} url={page_url}")

        except Exception as e:
            db.update_page_crawl_result(page_id, status=9, http_status=None, error_message=str(e))
            print(f"[collect] NG page_id={page_id} url={page_url} err={e}")

    pages_and_links = db.get_site_pages_and_links(site_id)
    out_path = export_to_xlsx(
        cfg.out_dir,
        site_base,
        pages_and_links,
        exclude_external=args.exclude_external,
        exclude_url_substrings=args.exclude_url,
        exclude_domains=args.exclude_domain,
    )

    print(f"[collect] done. pages={collected_pages}, new_links={collected_new_links}")
    print(f"[collect] xlsx exported: {out_path}")

def cmd_export_internal_links(args: argparse.Namespace) -> None:
    cfg = load_config()
    site_base = args.site

    db = DB(cfg.db_path)
    site_id = db.get_or_create_site(site_base)

    pages_and_links = db.get_site_pages_and_links(site_id)
    out_path = export_internal_links_to_xlsx(cfg.out_dir, site_base, pages_and_links)

    print(f"[export-internal-links] exported: {out_path}")

def cmd_export_external_links(args: argparse.Namespace) -> None:
    cfg = load_config()
    site_base = args.site

    db = DB(cfg.db_path)
    site_id = db.get_or_create_site(site_base)

    pages_and_links = db.get_site_pages_and_links(site_id)
    out_path = export_external_links_to_xlsx(
        cfg.out_dir,
        site_base,
        pages_and_links,
        exclude_domain_contains=args.exclude_domain_contains,
    )

    print(f"[export-external-links] exported: {out_path}")

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="scraper")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("discover", help="Discover pages (sitemap first, fallback to crawling entry)")
    p1.add_argument("--site", required=True, help="Base URL, ex: https://example.com")
    p1.add_argument("--entry", required=False, help="Entry URL for crawl, ex: https://example.com/")
    p1.add_argument("--export-pages", action="store_true", help="Export discovered pages to Excel (.xlsx)")
    p1.set_defaults(func=cmd_discover)

    p2 = sub.add_parser("collect", help="Collect links per page and export XML")
    p2.add_argument("--site", required=True, help="Base URL, ex: https://example.com")
    p2.add_argument("--recrawl", action="store_true", help="Include pages.status=1")
    p2.add_argument("--all", action="store_true", help="Include failed pages too (status=9)")
    p2.set_defaults(func=cmd_collect)
    p2.add_argument("--exclude-external", action="store_true", help="Exclude external links from export")
    p2.add_argument("--exclude-url", action="append", default=[], help="Exclude links by URL substring (repeatable)")
    p2.add_argument("--exclude-domain", action="append", default=[], help="Exclude links by domain (repeatable)")


    p3 = sub.add_parser("add-page", help="Add a page manually")
    p3.add_argument("--site", required=True, help="Base URL, ex: https://example.com")
    p3.add_argument("--url", required=True, help="Page URL to add")
    p3.set_defaults(func=cmd_add_page)
    p3 = sub.add_parser("export-internal-links", help="Export internal links from DB to Excel")
    p3.add_argument("--site", required=True, help="Target site base url (e.g. https://example.com)")
    p3.set_defaults(func=cmd_export_internal_links)

    p4 = sub.add_parser("export-external-links", help="Export external links from DB to Excel")
    p4.add_argument("--site", required=True, help="Target site base url (e.g. https://example.com)")
    p4.set_defaults(func=cmd_export_external_links)
    p4.add_argument(
        "--exclude-domain-contains",
        action="append",
        default=[],
        help="Exclude external links if domain contains this substring (repeatable)",
    )

    return parser

def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)

if __name__ == "__main__":
    main()
