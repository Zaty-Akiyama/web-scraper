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


def export_internal_links_to_xlsx(
    out_dir: Path,
    site_base_url: str,
    pages_and_links: list[dict[str, Any]],
) -> Path:
    """
    DB上の pages_and_links から「内部リンクだけ」を抽出して Excel 出力する。
    ※ ネットワークアクセスなし
    """
    out_dir.mkdir(parents=True, exist_ok=True)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = out_dir / f"{ts}_internal_links.xlsx"

    wb = Workbook()

    # Summary
    ws0 = wb.active
    ws0.title = "Summary"
    ws0["A1"] = "site"
    ws0["B1"] = site_base_url
    ws0["A2"] = "generated_at"
    ws0["B2"] = ts

    internal_count = 0
    for item in pages_and_links:
        for l in item["links"]:
            if int(l.get("is_external") or 0) == 0:
                internal_count += 1

    ws0["A4"] = "internal_links"
    ws0["B4"] = internal_count

    ws0.column_dimensions["A"].width = 18
    ws0.column_dimensions["B"].width = 80
    for r in range(1, 5):
        ws0.cell(row=r, column=1).font = Font(bold=True)

    # Links（内部リンクのみ）
    ws1 = wb.create_sheet("Links")
    header = ["link_id", "page_id", "page_url", "link_text", "href", "resolved_url", "first_seen_at"]
    ws1.append(header)

    for item in pages_and_links:
        p = item["page"]
        page_url = p.get("url")

        for l in item["links"]:
            if int(l.get("is_external") or 0) != 0:
                continue  # 外部リンクは除外

            ws1.append(
                [
                    l.get("id"),
                    l.get("page_id"),
                    page_url,
                    l.get("link_text") or "",
                    l.get("href") or "",
                    l.get("resolved_url") or "",
                    _try_parse_iso(l.get("first_seen_at") or ""),
                ]
            )

    _apply_header_style(ws1, 1)
    _set_col_widths(ws1, {1: 10, 2: 10, 3: 70, 4: 40, 5: 60, 6: 70, 7: 22})
    ws1.freeze_panes = "A2"
    ws1.auto_filter.ref = f"A1:{get_column_letter(len(header))}1"

    for r in range(2, ws1.max_row + 1):
        cell = ws1.cell(row=r, column=7)
        if isinstance(cell.value, datetime):
            cell.number_format = "yyyy-mm-dd hh:mm:ss"

    _apply_body_style(ws1, 2, ws1.max_row, len(header), wrap_cols={3, 4, 5, 6})

    wb.save(out_path)
    return out_path
