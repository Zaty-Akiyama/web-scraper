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


def export_pages_to_xlsx(out_dir: Path, site_base_url: str, pages: list[dict[str, Any]]) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = out_dir / f"{ts}_pages.xlsx"

    wb = Workbook()

    # Summary
    ws0 = wb.active
    ws0.title = "Summary"
    ws0["A1"] = "site"
    ws0["B1"] = site_base_url
    ws0["A2"] = "generated_at"
    ws0["B2"] = ts
    ws0["A4"] = "pages"
    ws0["B4"] = len(pages)

    ws0.column_dimensions["A"].width = 18
    ws0.column_dimensions["B"].width = 80
    for r in range(1, 5):
        ws0.cell(row=r, column=1).font = Font(bold=True)

    # Pages
    ws1 = wb.create_sheet("Pages")

    header = [
        "page_id",
        "url",
        "status",
        "discovered_at",
        "source_page_id",
        "last_crawled_at",
        "http_status",
        "error_message",
    ]
    ws1.append(header)

    for p in pages:
        ws1.append(
            [
                p.get("id"),
                p.get("url"),
                p.get("status"),
                _try_parse_iso(p.get("discovered_at") or ""),
                p.get("source_page_id"),
                _try_parse_iso(p.get("last_crawled_at") or ""),
                p.get("http_status"),
                p.get("error_message") or "",
            ]
        )

    _apply_header_style(ws1, 1)
    _set_col_widths(ws1, {1: 10, 2: 90, 3: 10, 4: 22, 5: 14, 6: 22, 7: 12, 8: 40})
    ws1.freeze_panes = "A2"
    ws1.auto_filter.ref = f"A1:{get_column_letter(len(header))}1"

    # 日付フォーマット
    for r in range(2, ws1.max_row + 1):
        for c in (4, 6):
            cell = ws1.cell(row=r, column=c)
            if isinstance(cell.value, datetime):
                cell.number_format = "yyyy-mm-dd hh:mm:ss"

    _apply_body_style(ws1, 2, ws1.max_row, len(header), wrap_cols={2, 8})

    wb.save(out_path)
    return out_path
