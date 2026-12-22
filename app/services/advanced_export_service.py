"""Binary Excel (.xlsx) and PDF (.pdf) report generation services."""

import io
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal
from fpdf import FPDF
from fpdf.enums import XPos, YPos
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

_CURRENCY_PDF_MAP = {
    "₹": "INR ",
    "€": "EUR ",
    "£": "GBP ",
    "¥": "JPY ",
    "$": "$",
    "A$": "AUD ",
    "C$": "CAD ",
}


def _safe_text(value):
    """Prevent spreadsheet formula injection for exported string cells."""
    text = str(value if value is not None else "")
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


def _pdf_currency_prefix(currency_symbol):
    """Convert Unicode currency symbols to ASCII-safe prefixes for Helvetica."""
    symbol = str(currency_symbol or "₹")
    if symbol in _CURRENCY_PDF_MAP:
        return _CURRENCY_PDF_MAP[symbol]
    return symbol.replace("₹", "INR ").encode("latin-1", "replace").decode("latin-1")


def _pdf_safe(value):
    """Sanitize text so core FPDF Helvetica (latin-1) never raises encoding errors."""
    text = str(value if value is not None else "")
    text = text.replace("₹", "INR ").replace("\u2013", "-").replace("\u2014", "-")
    text = text.replace("\u2018", "'").replace("\u2019", "'")
    text = text.replace("\u201c", '"').replace("\u201d", '"')
    return text.encode("latin-1", "replace").decode("latin-1")


def _format_date(value):
    if isinstance(value, date):
        return value.isoformat()
    return str(value or "")[:10]


def _compute_category_breakdown(transactions):
    totals = defaultdict(lambda: {"total": 0.0, "count": 0})
    grand_total = 0.0
    for tx in transactions:
        cat = str(tx.get("category") or "Miscellaneous")
        amt = float(Decimal(str(tx.get("amount", 0))).quantize(Decimal("0.01")))
        totals[cat]["total"] += amt
        totals[cat]["count"] += 1
        grand_total += amt

    rows = []
    for cat, stats in sorted(totals.items(), key=lambda kv: kv[1]["total"], reverse=True):
        total = round(stats["total"], 2)
        share = round((total / grand_total) * 100.0, 1) if grand_total > 0 else 0.0
        rows.append(
            {
                "category": cat,
                "count": stats["count"],
                "total": total,
                "share_pct": share,
            }
        )
    return rows, round(grand_total, 2)


def build_xlsx_export(transactions, summary=None, title="Expense Report"):
    """Build a formatted multi-sheet Excel (.xlsx) workbook and return raw bytes."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Expenses"

    # Palette & reusable styles
    navy_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    accent_fill = PatternFill(start_color="2563EB", end_color="2563EB", fill_type="solid")
    zebra_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
    total_fill = PatternFill(start_color="E2E8F0", end_color="E2E8F0", fill_type="solid")

    thin_side = Side(style="thin", color="CBD5E1")
    border_cell = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

    title_font = Font(name="Calibri", size=15, bold=True, color="FFFFFF")
    meta_font = Font(name="Calibri", size=10, italic=True, color="475569")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    body_font = Font(name="Calibri", size=10, color="0F172A")
    total_font = Font(name="Calibri", size=11, bold=True, color="0F172A")

    # Title banner
    ws.merge_cells("A1:D1")
    title_cell = ws["A1"]
    title_cell.value = str(title)
    title_cell.font = title_font
    title_cell.fill = navy_fill
    title_cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 30

    ws.merge_cells("A2:D2")
    meta_cell = ws["A2"]
    generated_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    period_note = ""
    if isinstance(summary, dict) and summary.get("period"):
        period_note = f"  |  Period: {summary['period']}"
    meta_cell.value = f"Generated on {generated_str}{period_note}"
    meta_cell.font = meta_font
    meta_cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 20

    # Header row
    headers = ["Date", "Category", "Description", "Amount"]
    header_row = 4
    for col_idx, text in enumerate(headers, start=1):
        cell = ws.cell(row=header_row, column=col_idx, value=text)
        cell.font = header_font
        cell.fill = accent_fill
        cell.alignment = Alignment(
            horizontal="right" if col_idx == 4 else "left",
            vertical="center",
        )
        cell.border = border_cell
    ws.row_dimensions[header_row].height = 24

    # Data rows
    start_row = header_row + 1
    for offset, tx in enumerate(transactions):
        row_idx = start_row + offset
        amt = float(Decimal(str(tx.get("amount", 0))).quantize(Decimal("0.01")))
        row_values = [
            _format_date(tx.get("transaction_date")),
            _safe_text(tx.get("category", "")),
            _safe_text(tx.get("description", "")),
            amt,
        ]
        fill = zebra_fill if offset % 2 == 1 else None
        for col_idx, value in enumerate(row_values, start=1):
            cell = ws.cell(row=row_idx, column=col_idx, value=value)
            cell.font = body_font
            cell.border = border_cell
            if fill:
                cell.fill = fill
            if col_idx == 4:
                cell.number_format = "#,##0.00"
                cell.alignment = Alignment(horizontal="right", vertical="center")
            else:
                cell.alignment = Alignment(horizontal="left", vertical="center")

    end_row = start_row + len(transactions) - 1
    total_row = start_row + len(transactions)

    ws.merge_cells(start_row=total_row, start_column=1, end_row=total_row, end_column=3)
    label_cell = ws.cell(row=total_row, column=1, value=f"Total ({len(transactions)} transaction(s))")
    label_cell.font = total_font
    label_cell.fill = total_fill
    label_cell.alignment = Alignment(horizontal="right", vertical="center")
    for c in range(1, 4):
        ws.cell(row=total_row, column=c).fill = total_fill
        ws.cell(row=total_row, column=c).border = border_cell

    sum_cell = ws.cell(
        row=total_row,
        column=4,
        value=f"=SUM(D{start_row}:D{end_row})" if transactions else 0.0,
    )
    sum_cell.font = total_font
    sum_cell.fill = total_fill
    sum_cell.number_format = "#,##0.00"
    sum_cell.alignment = Alignment(horizontal="right", vertical="center")
    sum_cell.border = border_cell
    ws.row_dimensions[total_row].height = 24

    ws.freeze_panes = f"A{start_row}"
    ws.auto_filter.ref = f"A{header_row}:D{max(header_row, end_row)}"

    # Auto-width columns (safe upper bound)
    min_widths = {1: 14, 2: 20, 3: 36, 4: 16}
    for col_idx in range(1, 5):
        max_len = min_widths[col_idx]
        for row_idx in range(header_row, total_row + 1):
            val = ws.cell(row=row_idx, column=col_idx).value
            if val is not None and not str(val).startswith("="):
                max_len = max(max_len, len(str(val)) + 4)
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max_len, 60)

    # Sheet 2: Summary & Category Breakdown
    ws_sum = wb.create_sheet(title="Summary")
    ws_sum.merge_cells("A1:D1")
    s_title = ws_sum["A1"]
    s_title.value = f"{title} — Summary"
    s_title.font = title_font
    s_title.fill = navy_fill
    s_title.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws_sum.row_dimensions[1].height = 30

    cat_rows, grand_total = _compute_category_breakdown(transactions)
    tx_count = len(transactions)
    avg_tx = round(grand_total / tx_count, 2) if tx_count > 0 else 0.0

    overview = [
        ("Report Title", str(title)),
        ("Generated On", generated_str),
        ("Total Transactions", tx_count),
        ("Total Expenses", grand_total),
        ("Average Transaction", avg_tx),
    ]
    if isinstance(summary, dict):
        if summary.get("period"):
            overview.append(("Period / Filters", str(summary["period"])))
        if summary.get("total_income") is not None:
            overview.append(("Total Income", float(summary["total_income"])))
        if summary.get("net_cashflow") is not None:
            overview.append(("Net Cashflow", float(summary["net_cashflow"])))

    row_cursor = 3
    for metric_label, metric_val in overview:
        lbl = ws_sum.cell(row=row_cursor, column=1, value=metric_label)
        lbl.font = Font(name="Calibri", size=10, bold=True, color="334155")
        lbl.fill = zebra_fill
        lbl.border = border_cell

        val_cell = ws_sum.cell(row=row_cursor, column=2, value=metric_val)
        val_cell.font = body_font
        val_cell.border = border_cell
        if isinstance(metric_val, float):
            val_cell.number_format = "#,##0.00"
            val_cell.alignment = Alignment(horizontal="right", vertical="center")
        row_cursor += 1

    row_cursor += 1
    ws_sum.cell(row=row_cursor, column=1, value="Category Breakdown").font = Font(
        name="Calibri", size=12, bold=True, color="0F172A"
    )
    row_cursor += 1

    cat_headers = ["Category", "Transactions", "Total Amount", "Share (%)"]
    for col_idx, h_text in enumerate(cat_headers, start=1):
        c = ws_sum.cell(row=row_cursor, column=col_idx, value=h_text)
        c.font = header_font
        c.fill = accent_fill
        c.border = border_cell
        c.alignment = Alignment(
            horizontal="right" if col_idx > 1 else "left",
            vertical="center",
        )
    row_cursor += 1

    if cat_rows:
        for idx, item in enumerate(cat_rows):
            fill = zebra_fill if idx % 2 == 1 else None
            vals = [item["category"], item["count"], item["total"], item["share_pct"]]
            for col_idx, v in enumerate(vals, start=1):
                c = ws_sum.cell(row=row_cursor, column=col_idx, value=v)
                c.font = body_font
                c.border = border_cell
                if fill:
                    c.fill = fill
                if col_idx == 3:
                    c.number_format = "#,##0.00"
                    c.alignment = Alignment(horizontal="right", vertical="center")
                elif col_idx == 4:
                    c.number_format = '0.0"%"'
                    c.alignment = Alignment(horizontal="right", vertical="center")
                elif col_idx == 2:
                    c.alignment = Alignment(horizontal="right", vertical="center")
            row_cursor += 1
    else:
        c = ws_sum.cell(row=row_cursor, column=1, value="No transactions in selected filter.")
        c.font = meta_font

    for col_idx, width in enumerate((24, 16, 18, 14), start=1):
        ws_sum.column_dimensions[get_column_letter(col_idx)].width = width

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


class _ExpenseReportPDF(FPDF):
    def __init__(self, report_title, generated_on):
        super().__init__(orientation="P", unit="mm", format="A4")
        self.report_title = _pdf_safe(report_title)
        self.generated_on = _pdf_safe(generated_on)
        self.alias_nb_pages()

    def header(self):
        if self.page_no() == 1:
            self.set_fill_color(15, 23, 42)
            self.rect(0, 0, 210, 28, style="F")
            self.set_xy(14, 7)
            self.set_font("Helvetica", "B", 16)
            self.set_text_color(255, 255, 255)
            self.cell(0, 8, self.report_title, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            self.set_x(14)
            self.set_font("Helvetica", "", 9)
            self.set_text_color(203, 213, 225)
            self.cell(0, 6, f"Generated on {self.generated_on}", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            self.ln(8)
        else:
            self.set_font("Helvetica", "I", 8)
            self.set_text_color(100, 116, 139)
            self.cell(0, 6, f"{self.report_title} (continued)", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            self.ln(2)

    def footer(self):
        self.set_y(-13)
        self.set_font("Helvetica", "", 8)
        self.set_text_color(100, 116, 139)
        self.cell(
            0,
            8,
            f"Personal Expense Tracker  |  Page {self.page_no()} / {{nb}}",
            align="C",
        )


def _draw_table_header(pdf, col_widths):
    pdf.set_fill_color(37, 99, 235)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 9.5)
    headers = [("Date", "L"), ("Category", "L"), ("Description", "L"), ("Amount", "R")]
    for (label, align), width in zip(headers, col_widths):
        pdf.cell(width, 8, label, border=0, align=align, fill=True)
    pdf.ln()


def build_pdf_export(
    transactions,
    summary=None,
    title="Personal Expense Report",
    currency_symbol="₹",
):
    """Build a polished binary PDF report using fpdf2 with latin-1 safe currency."""
    cur_prefix = _pdf_currency_prefix(currency_symbol)
    generated_on = datetime.now().strftime("%Y-%m-%d %H:%M")

    pdf = _ExpenseReportPDF(title, generated_on)
    pdf.set_auto_page_break(auto=True, margin=16)
    pdf.set_margins(14, 14, 14)
    pdf.add_page()

    cat_rows, grand_total = _compute_category_breakdown(transactions)
    tx_count = len(transactions)
    avg_tx = round(grand_total / tx_count, 2) if tx_count > 0 else 0.0
    top_cat = cat_rows[0]["category"] if cat_rows else "N/A"

    # Optional filter period subtitle
    if isinstance(summary, dict) and summary.get("period"):
        pdf.set_font("Helvetica", "I", 9.5)
        pdf.set_text_color(71, 85, 105)
        pdf.cell(0, 6, _pdf_safe(f"Filter Period: {summary['period']}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(2)

    # KPI Summary Cards
    cards = [
        ("TOTAL SPENT", f"{cur_prefix}{grand_total:,.2f}"),
        ("TRANSACTIONS", str(tx_count)),
        ("AVG / EXPENSE", f"{cur_prefix}{avg_tx:,.2f}"),
        ("TOP CATEGORY", _pdf_safe(top_cat)[:18]),
    ]
    card_gap = 4
    usable_w = 210 - 28  # 182 mm
    card_w = (usable_w - card_gap * 3) / 4
    y_top = pdf.get_y()
    for idx, (label, value) in enumerate(cards):
        x = 14 + idx * (card_w + card_gap)
        pdf.set_fill_color(248, 250, 252)
        pdf.set_draw_color(226, 232, 240)
        pdf.rect(x, y_top, card_w, 16, style="DF")
        pdf.set_xy(x + 2.5, y_top + 2.5)
        pdf.set_font("Helvetica", "B", 6.8)
        pdf.set_text_color(100, 116, 139)
        pdf.cell(card_w - 5, 4, label)
        pdf.set_xy(x + 2.5, y_top + 7.5)
        pdf.set_font("Helvetica", "B", 9.5)
        pdf.set_text_color(15, 23, 42)
        pdf.cell(card_w - 5, 6, _pdf_safe(value))
    pdf.set_y(y_top + 22)

    # Transaction Table
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(0, 7, "Expense Ledger", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(1)

    col_widths = (25, 36, 87, 34)  # Total = 182 mm
    _draw_table_header(pdf, col_widths)

    if not transactions:
        pdf.set_font("Helvetica", "I", 9.5)
        pdf.set_text_color(100, 116, 139)
        pdf.cell(
            sum(col_widths),
            10,
            "No transactions matched the selected filters.",
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
            align="C",
        )
    else:
        pdf.set_font("Helvetica", "", 8.8)
        for idx, tx in enumerate(transactions):
            if pdf.get_y() > 268:
                pdf.add_page()
                _draw_table_header(pdf, col_widths)
                pdf.set_font("Helvetica", "", 8.8)

            fill = idx % 2 == 1
            if fill:
                pdf.set_fill_color(248, 250, 252)
            pdf.set_text_color(15, 23, 42)

            tx_date = _pdf_safe(_format_date(tx.get("transaction_date")))
            category = _pdf_safe(tx.get("category", ""))[:22]
            desc = _pdf_safe(tx.get("description", ""))
            if len(desc) > 52:
                desc = desc[:49] + "..."
            amt = float(Decimal(str(tx.get("amount", 0))).quantize(Decimal("0.01")))
            amt_str = f"{cur_prefix}{amt:,.2f}"

            pdf.cell(col_widths[0], 7, tx_date, border=0, align="L", fill=fill)
            pdf.cell(col_widths[1], 7, category, border=0, align="L", fill=fill)
            pdf.cell(col_widths[2], 7, desc, border=0, align="L", fill=fill)
            pdf.cell(col_widths[3], 7, amt_str, border=0, align="R", fill=fill)
            pdf.ln()

    # Totals row
    pdf.set_draw_color(15, 23, 42)
    pdf.set_line_width(0.4)
    y_line = pdf.get_y() + 1
    pdf.line(14, y_line, 196, y_line)
    pdf.ln(2)
    pdf.set_fill_color(226, 232, 240)
    pdf.set_font("Helvetica", "B", 10)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(
        col_widths[0] + col_widths[1] + col_widths[2],
        8,
        f"Total ({tx_count} transaction{'s' if tx_count != 1 else ''})",
        align="R",
        fill=True,
    )
    pdf.cell(col_widths[3], 8, f"{cur_prefix}{grand_total:,.2f}", align="R", fill=True)
    pdf.ln(10)

    # Category Summary section (if rows exist)
    if cat_rows:
        if pdf.get_y() > 235:
            pdf.add_page()
        pdf.set_font("Helvetica", "B", 11)
        pdf.set_text_color(15, 23, 42)
        pdf.cell(0, 7, "Category Breakdown", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(1)

        cat_widths = (78, 30, 44, 30)  # 182 mm
        pdf.set_fill_color(15, 23, 42)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Helvetica", "B", 9)
        for (lbl, align), width in zip(
            [("Category", "L"), ("Count", "R"), ("Total", "R"), ("Share", "R")],
            cat_widths,
        ):
            pdf.cell(width, 7, lbl, align=align, fill=True)
        pdf.ln()

        pdf.set_font("Helvetica", "", 9)
        for idx, item in enumerate(cat_rows):
            if pdf.get_y() > 270:
                pdf.add_page()
            fill = idx % 2 == 1
            if fill:
                pdf.set_fill_color(248, 250, 252)
            pdf.set_text_color(15, 23, 42)
            pdf.cell(cat_widths[0], 6.5, _pdf_safe(item["category"]), align="L", fill=fill)
            pdf.cell(cat_widths[1], 6.5, str(item["count"]), align="R", fill=fill)
            pdf.cell(
                cat_widths[2],
                6.5,
                f"{cur_prefix}{item['total']:,.2f}",
                align="R",
                fill=fill,
            )
            pdf.cell(cat_widths[3], 6.5, f"{item['share_pct']:.1f}%", align="R", fill=fill)
            pdf.ln()

    output = pdf.output()
    return bytes(output) if isinstance(output, (bytearray, memoryview)) else output
