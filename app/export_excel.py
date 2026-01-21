from __future__ import annotations

from pathlib import Path
from datetime import datetime, timezone
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter


def _try_parse_iso(dt_str: str):
    if not dt_str:
        return ""
    try:
        dt = datetime.fromisoformat(dt_str)
        if dt.tzinfo is not None:
            dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
        return dt
    except Exception:
        return dt_str


def _set_col_widths(ws, widths: dict[int, float]):
    for col_idx, w in widths.items():
        ws.column_dimensions[get_column_letter(col_idx)].width = w


def _apply_header_style(ws, header_row: int = 1):
    header_fill = PatternFill("solid", fgColor="1F2937")
    header_font = Font(bold=True, color="FFFFFF")
    header_alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    thin = Side(style="thin", color="D1D5DB")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    for cell in ws[header_row]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = header_alignment
        cell.border = border

    ws.row_dimensions[header_row].height = 20


def _apply_body_style(ws, start_row: int, end_row: int, end_col: int, wrap_cols: set[int] | None = None):
    thin = Side(style="thin", color="E5E7EB")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    wrap_cols = wrap_cols or set()

    for r in range(start_row, end_row + 1):
        for c in range(1, end_col + 1):
            cell = ws.cell(row=r, column=c)
            cell.border = border
            if c in wrap_cols:
                cell.alignment = Alignment(vertical="top", wrap_text=True)
            else:
                cell.alignment = Alignment(vertical="top")


def export_to_xlsx(
    out_dir: Path,
    site_base_url: str,
    pages_and_links: list[dict[str, Any]],
    exclude_external: bool = False,
    exclude_url_substrings: list[str] | None = None,
    exclude_domains: list[str] | None = None,
) -> Path:

    out_dir.mkdir(parents=True, exist_ok=True)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{ts}.xlsx"
    out_path = out_dir / filename

    wb = Workbook()

    ws0 = wb.active
    ws0.title = "Summary"
    ws0["A1"] = "site"
    ws0["B1"] = site_base_url
    ws0["A2"] = "generated_at"
    ws0["B2"] = ts

    page_count = len(pages_and_links)
    link_count = sum(len(x["links"]) for x in pages_and_links)

    ws0["A4"] = "pages"
    ws0["B4"] = page_count
    ws0["A5"] = "links"
    ws0["B5"] = link_count

    ws0.column_dimensions["A"].width = 18
    ws0.column_dimensions["B"].width = 80
    for r in range(1, 6):
        ws0.cell(row=r, column=1).font = Font(bold=True)

    ws1 = wb.create_sheet("Pages")
    pages_header = ["page_id", "url", "status", "discovered_at", "last_crawled_at", "http_status", "error_message"]
    ws1.append(pages_header)

    for item in pages_and_links:
        p = item["page"]
        ws1.append([
            p.get("id"),
            p.get("url"),
            p.get("status"),
            _try_parse_iso(p.get("discovered_at") or ""),
            _try_parse_iso(p.get("last_crawled_at") or ""),
            p.get("http_status"),
            p.get("error_message") or "",
        ])

    _apply_header_style(ws1, 1)
    _set_col_widths(ws1, {1: 10, 2: 80, 3: 10, 4: 22, 5: 22, 6: 12, 7: 40})
    ws1.freeze_panes = "A2"
    ws1.auto_filter.ref = f"A1:{get_column_letter(len(pages_header))}1"

    for r in range(2, ws1.max_row + 1):
        for c in (4, 5):
            cell = ws1.cell(row=r, column=c)
            if isinstance(cell.value, datetime):
                cell.number_format = "yyyy-mm-dd hh:mm:ss"

    _apply_body_style(ws1, 2, ws1.max_row, len(pages_header), wrap_cols={2, 7})

    # Links
    ws2 = wb.create_sheet("Links")
    links_header = ["link_id", "page_id", "page_url", "link_text", "href", "resolved_url", "is_external", "first_seen_at"]
    ws2.append(links_header)

    exclude_url_substrings = exclude_url_substrings or []
    exclude_domains = exclude_domains or []

    # normalize helpers
    def _norm_domain(d: str) -> str:
        return (d or "").strip().lower().lstrip(".")

    ex_domains = {_norm_domain(d) for d in exclude_domains if d and d.strip()}

    def _should_exclude(l: dict[str, Any]) -> bool:
        href = (l.get("href") or "")
        resolved = (l.get("resolved_url") or "")
        is_external = bool(l.get("is_external"))

        if exclude_external and is_external:
            return True

        # URL substring match
        for s in exclude_url_substrings:
            if not s:
                continue
            if s in href or s in resolved:
                return True

        # domain match (resolved_url優先、なければhref)
        from urllib.parse import urlparse
        target = resolved or href
        try:
            host = urlparse(target).netloc.lower()
        except Exception:
            host = ""

        host = host.split(":")[0].lstrip(".")

        # hostが sub.example.com でも example.com 指定で除外したい
        for d in ex_domains:
            if host == d or host.endswith("." + d):
                return True

        return False

    written = 0

    for item in pages_and_links:
        p = item["page"]
        page_url = p.get("url")

        for l in item["links"]:
            if _should_exclude(l):
                continue

            ws2.append([
                l.get("id"),
                l.get("page_id"),
                page_url,
                l.get("link_text") or "",
                l.get("href") or "",
                l.get("resolved_url") or "",
                l.get("is_external"),
                _try_parse_iso(l.get("first_seen_at") or ""),
            ])
            written += 1

    _apply_header_style(ws2, 1)
    _set_col_widths(ws2, {1: 10, 2: 10, 3: 70, 4: 40, 5: 60, 6: 70, 7: 12, 8: 22})
    ws2.freeze_panes = "A2"
    ws2.auto_filter.ref = f"A1:{get_column_letter(len(links_header))}1"

    for r in range(2, ws2.max_row + 1):
        cell = ws2.cell(row=r, column=8)
        if isinstance(cell.value, datetime):
            cell.number_format = "yyyy-mm-dd hh:mm:ss"

    _apply_body_style(ws2, 2, ws2.max_row, len(links_header), wrap_cols={3, 4, 5, 6})

    wb.save(out_path)
    return out_path
