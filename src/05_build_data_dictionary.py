"""
src/05_build_data_dictionary.py
-------------------------------
Builds docs/Data_Dictionary.xlsx (Prompt P5) with clean Excel formatting,
documenting every table and column in the Credit Card Fraud star schema plus
the derived rule-scoring fields and fraud rules sheet.

Uses openpyxl when installed, with a pure-stdlib OpenXML (.xlsx) fallback so
the script always succeeds with zero extra dependencies.
"""

from __future__ import annotations

import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

ROOT_DIR = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT_DIR / "docs" / "Data_Dictionary.xlsx"

ROWS = [
    ("dim_date", "date_key", "INTEGER (PK)", "Surrogate calendar date key in YYYYMMDD format", "20250115; unique, NOT NULL"),
    ("dim_date", "full_date", "DATE / TEXT", "ISO calendar date", "2025-01-15; UNIQUE, NOT NULL"),
    ("dim_date", "year", "INTEGER", "4-digit calendar year", "2025; CHECK BETWEEN 2000 AND 2100"),
    ("dim_date", "quarter", "INTEGER", "Calendar quarter (1-4)", "1; CHECK BETWEEN 1 AND 4"),
    ("dim_date", "month", "INTEGER", "Month number (1-12)", "10; CHECK BETWEEN 1 AND 12"),
    ("dim_date", "month_name", "TEXT / VARCHAR2(15)", "Abbreviated month name", "Oct"),
    ("dim_date", "day_of_week", "TEXT / VARCHAR2(15)", "Full weekday name", "Wednesday"),
    ("dim_date", "is_weekend", "INTEGER", "1 if Saturday or Sunday, else 0", "0 or 1; CHECK IN (0,1)"),
    ("dim_customer", "customer_key", "INTEGER (PK)", "Surrogate key for cardholder", "1..400; NOT NULL"),
    ("dim_customer", "customer_id", "TEXT / VARCHAR2(20)", "Business cardholder identifier", "CUST0001; UNIQUE"),
    ("dim_customer", "customer_name", "TEXT / VARCHAR2(100)", "Synthetic cardholder full name", "Aarav Sharma"),
    ("dim_customer", "age", "INTEGER", "Cardholder age in years", "34; CHECK BETWEEN 18 AND 100"),
    ("dim_customer", "gender", "TEXT / VARCHAR2(10)", "Standardized gender category", "Female / Male / Other"),
    ("dim_customer", "home_region", "TEXT / VARCHAR2(20)", "Primary domestic region of cardholder", "North / South / East / West / Central"),
    ("dim_customer", "home_city", "TEXT / VARCHAR2(60)", "Home city of cardholder", "Bengaluru"),
    ("dim_customer", "card_tier", "TEXT / VARCHAR2(20)", "Credit card product tier", "Classic / Gold / Platinum / Signature"),
    ("dim_customer", "credit_limit", "REAL / NUMBER(12,2)", "Assigned card credit limit (INR)", "150000.00; CHECK > 0"),
    ("dim_customer", "account_open_date", "DATE / TEXT", "Date card account was opened", "2022-06-14"),
    ("dim_merchant", "merchant_key", "INTEGER (PK)", "Surrogate key for merchant", "1..80; NOT NULL"),
    ("dim_merchant", "merchant_id", "TEXT / VARCHAR2(20)", "Business merchant identifier", "MRC012; UNIQUE"),
    ("dim_merchant", "merchant_name", "TEXT / VARCHAR2(120)", "Merchant display name", "Electronics Hub Mumbai #19"),
    ("dim_merchant", "category", "TEXT / VARCHAR2(40)", "Merchant spending category", "Grocery, Electronics, Jewelry, Travel, etc."),
    ("dim_merchant", "merchant_region", "TEXT / VARCHAR2(20)", "Region where merchant operates", "North / South / East / West / Central / International"),
    ("dim_merchant", "merchant_city", "TEXT / VARCHAR2(60)", "City where merchant is registered", "Mumbai (missing imputed as 'Unknown')"),
    ("dim_merchant", "risk_level", "TEXT / VARCHAR2(10)", "Inherent category fraud-risk rating", "Low / Medium / High"),
    ("dim_channel", "channel_key", "INTEGER (PK)", "Surrogate key for payment channel", "1..6; NOT NULL"),
    ("dim_channel", "channel_name", "TEXT / VARCHAR2(40)", "Transaction initiation channel", "POS Chip, Contactless, ATM, Online Web, Mobile App, International Online"),
    ("dim_channel", "is_card_present", "INTEGER", "1 if physical card used, 0 if online/CNP", "0 or 1; CHECK IN (0,1)"),
    ("fact_transactions", "txn_key", "INTEGER (PK)", "Surrogate transaction row key", "1..11996; sequential after cleaning"),
    ("fact_transactions", "transaction_id", "TEXT / VARCHAR2(20)", "Business transaction identifier", "TXN000123; UNIQUE"),
    ("fact_transactions", "date_key", "INTEGER (FK)", "Foreign key to dim_date.date_key", "20250412"),
    ("fact_transactions", "customer_key", "INTEGER (FK)", "Foreign key to dim_customer.customer_key", "42"),
    ("fact_transactions", "merchant_key", "INTEGER (FK)", "Foreign key to dim_merchant.merchant_key", "19"),
    ("fact_transactions", "channel_key", "INTEGER (FK)", "Foreign key to dim_channel.channel_key", "6"),
    ("fact_transactions", "txn_timestamp", "TIMESTAMP / TEXT", "Full ISO transaction timestamp", "2025-04-12 23:58:12"),
    ("fact_transactions", "txn_hour", "INTEGER", "Hour extracted from txn_timestamp (0-23)", "23; CHECK BETWEEN 0 AND 23"),
    ("fact_transactions", "amount", "REAL / NUMBER(12,2)", "Transaction amount (INR)", "14500.50; CHECK > 0 and < 1,000,000"),
    ("fact_transactions", "status", "TEXT / VARCHAR2(15)", "Authorization outcome", "Approved / Declined"),
    ("fact_transactions", "txn_region", "TEXT / VARCHAR2(20)", "Region where transaction occurred", "International / West / North / ..."),
    ("fact_transactions", "is_international", "INTEGER", "1 if cross-border transaction, else 0", "0 or 1; CHECK IN (0,1)"),
    ("fact_transactions", "distance_from_home_km", "REAL / NUMBER(10,2)", "Distance from cardholder home city (km)", "1420.50; CHECK >= 0"),
    ("fact_transactions", "is_fraud_label", "INTEGER", "Ground-truth fraud label for evaluation", "0 = Legit, 1 = Fraud (2.98%)"),
    ("derived_scored", "mins_since_prev", "REAL", "Minutes since previous txn by same customer (SQL LAG)", "4.50; handles midnight rollover"),
    ("derived_scored", "r1_high_amount", "INTEGER", "Rule 1: amount >= 20,000 OR >= 50% credit limit", "0 or 1"),
    ("derived_scored", "r2_velocity", "INTEGER", "Rule 2: <= 10 minutes since previous txn", "0 or 1"),
    ("derived_scored", "r3_night_high_risk", "INTEGER", "Rule 3: hour 00-04 AND (High risk OR intl) AND amount >= 5,000", "0 or 1"),
    ("derived_scored", "r4_geo_cnp", "INTEGER", "Rule 4: distance >= 800km AND card-not-present AND amount >= 8,000", "0 or 1"),
    ("derived_scored", "rules_triggered", "INTEGER", "Count of triggered rules (0-4)", "2"),
    ("derived_scored", "flagged_any", "INTEGER", "1 if rules_triggered >= 1 (high recall mode)", "0 or 1"),
    ("derived_scored", "flagged_2plus", "INTEGER", "1 if rules_triggered >= 2 (high precision mode)", "0 or 1"),
    ("derived_scored", "risk_band", "TEXT", "Categorical risk tier from rule count", "Low / Medium (1 Rule) / High (2+ Rules)"),
]

RULES_ROWS = [
    ("R1", "High Amount Outlier", "amount >= 20,000 OR amount >= 0.50 * credit_limit", "Unusually large charges relative to card limit", "Uses INR scale"),
    ("R2", "Velocity Burst (10 min)", "mins_since_prev <= 10.0 via SQL LAG() window", "Rapid back-to-back card testing / draining", "Handles midnight rollover (23:57 -> 00:02)"),
    ("R3", "Late-Night High-Risk", "txn_hour IN (0..4) AND (risk_level='High' OR is_international=1) AND amount >= 5,000", "Unattended late-night risky purchases", "00:00-04:59 risk window"),
    ("R4", "Geo CNP Anomaly", "distance_from_home_km >= 800 AND is_card_present=0 AND amount >= 8,000", "Remote card-not-present hijack", "Matches Online/Mobile/Intl Online channels"),
]


def _col_letter(idx: int) -> str:
    s = ""
    while idx > 0:
        idx, rem = divmod(idx - 1, 26)
        s = chr(65 + rem) + s
    return s


def _build_sheet_xml(headers: list[str], data_rows: list[tuple], widths: list[int], derived_col_idx: int | None = None) -> str:
    cols_xml = "".join(
        f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>'
        for i, w in enumerate(widths, start=1)
    )
    rows_xml = []
    # Header row (style 1)
    hcells = "".join(
        f'<c r="{_col_letter(c)}1" t="inlineStr" s="1"><is><t>{escape(str(val))}</t></is></c>'
        for c, val in enumerate(headers, start=1)
    )
    rows_xml.append(f'<row r="1" ht="22" customHeight="1">{hcells}</row>')

    for r_idx, row in enumerate(data_rows, start=2):
        if derived_col_idx is not None and row[derived_col_idx] == "derived_scored":
            style = "3"
        elif r_idx % 2 == 0:
            style = "2"
        else:
            style = "0"
        cells = "".join(
            f'<c r="{_col_letter(c)}{r_idx}" t="inlineStr" s="{style}"><is><t>{escape(str(val))}</t></is></c>'
            for c, val in enumerate(row, start=1)
        )
        rows_xml.append(f'<row r="{r_idx}">{cells}</row>')

    last_col = _col_letter(len(headers))
    last_row = len(data_rows) + 1
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<sheetViews><sheetView workbookViewId="0">'
        '<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>'
        '</sheetView></sheetViews>'
        f'<cols>{cols_xml}</cols>'
        f'<sheetData>{"".join(rows_xml)}</sheetData>'
        f'<autoFilter ref="A1:{last_col}{last_row}"/>'
        '</worksheet>'
    )


def write_xlsx_stdlib(path: Path) -> None:
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '<Override PartName="/xl/worksheets/sheet2.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '</Types>'
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        '</Relationships>'
    )
    wb_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets>'
        '<sheet name="Data Dictionary" sheetId="1" r:id="rId1"/>'
        '<sheet name="Fraud Rules" sheetId="2" r:id="rId2"/>'
        '</sheets>'
        '</workbook>'
    )
    wb_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/>'
        '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        '</Relationships>'
    )
    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<fonts count="2">'
        '<font><sz val="10"/><name val="Calibri"/></font>'
        '<font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>'
        '</fonts>'
        '<fills count="5">'
        '<fill><patternFill patternType="none"/></fill>'
        '<fill><patternFill patternType="gray125"/></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FF1F4E78"/></patternFill></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FFF2F6FA"/></patternFill></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FFFFF4E5"/></patternFill></fill>'
        '</fills>'
        '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="4">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf>'
        '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1" applyAlignment="1"><alignment horizontal="left" vertical="center"/></xf>'
        '<xf numFmtId="0" fontId="0" fillId="3" borderId="0" xfId="0" applyFill="1" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf>'
        '<xf numFmtId="0" fontId="0" fillId="4" borderId="0" xfId="0" applyFill="1" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf>'
        '</cellXfs>'
        '</styleSheet>'
    )
    sheet1 = _build_sheet_xml(
        ["table", "column", "type", "description", "example/rule"],
        ROWS,
        [22, 24, 22, 48, 42],
        derived_col_idx=0,
    )
    sheet2 = _build_sheet_xml(
        ["Rule ID", "Rule Name", "Logic", "Target Pattern", "Notes"],
        RULES_ROWS,
        [10, 24, 52, 38, 34],
    )

    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("xl/workbook.xml", wb_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", wb_rels)
        zf.writestr("xl/styles.xml", styles_xml)
        zf.writestr("xl/worksheets/sheet1.xml", sheet1)
        zf.writestr("xl/worksheets/sheet2.xml", sheet2)


def main() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font, PatternFill
        from openpyxl.utils import get_column_letter

        wb = Workbook()
        ws = wb.active
        ws.title = "Data Dictionary"
        headers = ["table", "column", "type", "description", "example/rule"]
        header_fill = PatternFill("solid", fgColor="1F4E78")
        header_font = Font(color="FFFFFF", bold=True, size=11)
        zebra_fill = PatternFill("solid", fgColor="F2F6FA")
        derived_fill = PatternFill("solid", fgColor="FFF4E5")

        ws.append(headers)
        for c in range(1, 6):
            cell = ws.cell(row=1, column=c)
            cell.fill, cell.font = header_fill, header_font
            cell.alignment = Alignment(horizontal="left", vertical="center")
        ws.row_dimensions[1].height = 24
        for r_idx, row in enumerate(ROWS, start=2):
            ws.append(list(row))
            fill = derived_fill if row[0] == "derived_scored" else (zebra_fill if r_idx % 2 == 0 else None)
            for c in range(1, 6):
                cell = ws.cell(row=r_idx, column=c)
                cell.alignment = Alignment(vertical="center", wrap_text=True)
                if fill:
                    cell.fill = fill
        for i, w in enumerate([22, 24, 22, 48, 42], start=1):
            ws.column_dimensions[get_column_letter(i)].width = w
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = f"A1:E{len(ROWS) + 1}"

        ws2 = wb.create_sheet("Fraud Rules")
        ws2.append(["Rule ID", "Rule Name", "Logic", "Target Pattern", "Notes"])
        for c in range(1, 6):
            cell = ws2.cell(row=1, column=c)
            cell.fill, cell.font = header_fill, header_font
        for r in RULES_ROWS:
            ws2.append(list(r))
        for i, w in enumerate([10, 24, 52, 38, 34], start=1):
            ws2.column_dimensions[get_column_letter(i)].width = w
        ws2.freeze_panes = "A2"
        wb.save(OUT_PATH)
        engine = "openpyxl"
    except ImportError:
        write_xlsx_stdlib(OUT_PATH)
        engine = "stdlib OpenXML"

    print(f"Data Dictionary saved ({engine}): {OUT_PATH} ({len(ROWS)} column definitions)")


if __name__ == "__main__":
    main()
