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


def export_external_links_to_xlsx(
    out_dir: Path,
    site_base_url: str,
    pages_and_links: list[dict[str, Any]],
    exclude_domain_contains: list[str] | None = None,
) -> Path:
    """
    DB上の pages_and_links から「外部リンクだけ」を抽出して Excel 出力する。
    さらに、リンク先ドメインが exclude_domain_contains のいずれかを含む場合は除外する（複数指定可）。
    ※ ネットワークアクセスなし
    """
    out_dir.mkdir(parents=True, exist_ok=True)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = out_dir / f"{ts}_external_links.xlsx"

    # 除外条件の正規化
    exclude_domain_contains = exclude_domain_contains or []
    exclude_domain_contains = [
        s.strip().lower()
        for s in exclude_domain_contains
        if s is not None and str(s).strip() != ""
    ]

    from urllib.parse import urlparse

    def _get_host(url: str) -> str:
        try:
            host = urlparse(url).netloc.lower()
        except Exception:
            host = ""
        # ポート除去
        host = host.split(":")[0]
        # 先頭のドット除去（念の為）
        return host.lstrip(".")

    wb = Workbook()

    # Summary
    ws0 = wb.active
    ws0.title = "Summary"
    ws0["A1"] = "site"
    ws0["B1"] = site_base_url
    ws0["A2"] = "generated_at"
    ws0["B2"] = ts

    # 外部リンク数（除外条件を反映）
    external_count = 0
    for item in pages_and_links:
        for l in item["links"]:
            if int(l.get("is_external") or 0) != 1:
                continue

            target = (l.get("resolved_url") or "") or (l.get("href") or "")
            host = _get_host(target)

            if host and exclude_domain_contains and any(s in host for s in exclude_domain_contains):
                continue

            external_count += 1

    ws0["A4"] = "external_links"
    ws0["B4"] = external_count
    ws0["A5"] = "exclude_domain_contains"
    ws0["B5"] = ", ".join(exclude_domain_contains) if exclude_domain_contains else ""

    ws0.column_dimensions["A"].width = 22
    ws0.column_dimensions["B"].width = 90
    for r in range(1, 6):
        ws0.cell(row=r, column=1).font = Font(bold=True)

    # Links（外部リンクのみ）
    ws1 = wb.create_sheet("Links")
    header = ["link_id", "page_id", "page_url", "link_text", "href", "resolved_url", "first_seen_at", "link_domain"]
    ws1.append(header)

    written = 0

    for item in pages_and_links:
        p = item["page"]
        page_url = p.get("url")

        for l in item["links"]:
            if int(l.get("is_external") or 0) != 1:
                continue  # 外部リンクだけ

            target = (l.get("resolved_url") or "") or (l.get("href") or "")
            host = _get_host(target)

            # ドメイン部分に指定文字列が含まれていたら除外（複数指定対応）
            if host and exclude_domain_contains and any(s in host for s in exclude_domain_contains):
                continue

            ws1.append(
                [
                    l.get("id"),
                    l.get("page_id"),
                    page_url,
                    l.get("link_text") or "",
                    l.get("href") or "",
                    l.get("resolved_url") or "",
                    _try_parse_iso(l.get("first_seen_at") or ""),
                    host,
                ]
            )
            written += 1

    _apply_header_style(ws1, 1)
    _set_col_widths(ws1, {1: 10, 2: 10, 3: 70, 4: 40, 5: 60, 6: 70, 7: 22, 8: 30})
    ws1.freeze_panes = "A2"
    ws1.auto_filter.ref = f"A1:{get_column_letter(len(header))}1"

    for r in range(2, ws1.max_row + 1):
        cell = ws1.cell(row=r, column=7)
        if isinstance(cell.value, datetime):
            cell.number_format = "yyyy-mm-dd hh:mm:ss"

    _apply_body_style(ws1, 2, ws1.max_row, len(header), wrap_cols={3, 4, 5, 6})

    wb.save(out_path)
    return out_path
