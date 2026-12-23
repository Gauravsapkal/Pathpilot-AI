"""Zero-dependency OpenXML (.xlsx) workbook builder using the Python standard library.

Generates clean, Excel/LibreOffice/Google-Sheets-compatible `.xlsx` spreadsheets
with styled header rows, frozen top header rows, automatic column widths, and
safe `inlineStr` cells so phone numbers like `+91 98765 43210` never trigger
spreadsheet formula evaluation.
"""

from __future__ import annotations

import io
import re
import zipfile
from typing import Any
from xml.sax.saxutils import escape

_INVALID_SHEET_CHARS_RE = re.compile(r"[\[\]:*?/\\]")
_INVALID_XML_CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _sanitize_xml_text(value: Any) -> str:
    if value is None:
        return ""
    text = str(value)
    return _INVALID_XML_CTRL_RE.sub("", text)


def _sanitize_sheet_title(title: str, used_titles: set[str]) -> str:
    cleaned = _INVALID_SHEET_CHARS_RE.sub(" ", title).strip() or "Sheet"
    base = cleaned[:31].strip() or "Sheet"
    candidate = base
    suffix = 2
    while candidate.lower() in used_titles:
        tail = f" ({suffix})"
        candidate = f"{base[: 31 - len(tail)]}{tail}"
        suffix += 1
    used_titles.add(candidate.lower())
    return candidate


def _col_letter(col_index_zero_based: int) -> str:
    idx = col_index_zero_based + 1
    letters: list[str] = []
    while idx > 0:
        idx, rem = divmod(idx - 1, 26)
        letters.append(chr(65 + rem))
    return "".join(reversed(letters))


def _cell_xml(col_idx: int, row_num: int, value: Any, style_id: int) -> str:
    ref = f"{_col_letter(col_idx)}{row_num}"
    if isinstance(value, bool):
        num = "1" if value else "0"
        return f'<c r="{ref}" t="b" s="{style_id}"><v>{num}</v></c>'
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return f'<c r="{ref}" s="{style_id}"><v>{value}</v></c>'
    text = _sanitize_xml_text(value)
    has_edge_ws = text.startswith(" ") or text.endswith(" ") or "\n" in text
    preserve = ' xml:space="preserve"' if has_edge_ws else ""
    return (
        f'<c r="{ref}" t="inlineStr" s="{style_id}">'
        f"<is><t{preserve}>{escape(text)}</t></is></c>"
    )


def _build_worksheet_xml(headers: list[str], rows: list[list[Any]]) -> str:
    col_widths: list[int] = [max(len(_sanitize_xml_text(h)) + 4, 12) for h in headers]
    for row in rows:
        for idx in range(min(len(headers), len(row))):
            cell_lines = _sanitize_xml_text(row[idx]).splitlines() or [""]
            longest_line = max(len(line) for line in cell_lines)
            col_widths[idx] = max(col_widths[idx], min(longest_line + 4, 48))

    cols_xml = "".join(
        f'<col min="{i + 1}" max="{i + 1}" width="{min(width, 52):.1f}" customWidth="1"/>'
        for i, width in enumerate(col_widths)
    )

    row_xml_parts: list[str] = []
    header_cells = "".join(
        _cell_xml(c_idx, 1, header, style_id=1) for c_idx, header in enumerate(headers)
    )
    row_xml_parts.append(f'<row r="1" ht="24" customHeight="1">{header_cells}</row>')

    for r_idx, row in enumerate(rows, start=2):
        style_id = 3 if (r_idx % 2 == 1) else 2
        padded = list(row[: len(headers)]) + [""] * max(0, len(headers) - len(row))
        cells_xml = "".join(
            _cell_xml(c_idx, r_idx, val, style_id=style_id)
            for c_idx, val in enumerate(padded)
        )
        row_xml_parts.append(f'<row r="{r_idx}">{cells_xml}</row>')

    last_col = _col_letter(max(0, len(headers) - 1))
    last_row = max(1, len(rows) + 1)
    dimension_ref = f"A1:{last_col}{last_row}"

    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f'<dimension ref="{dimension_ref}"/>'
        "<sheetViews>"
        '<sheetView workbookViewId="0">'
        '<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>'
        "</sheetView>"
        "</sheetViews>"
        '<sheetFormatPr defaultRowHeight="20"/>'
        f"<cols>{cols_xml}</cols>"
        f'<sheetData>{"".join(row_xml_parts)}</sheetData>'
        f'<autoFilter ref="{dimension_ref}"/>'
        "</worksheet>"
    )


def _build_styles_xml() -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<fonts count="2">'
        '<font><sz val="11"/><color rgb="FF0F172A"/><name val="Calibri"/></font>'
        '<font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>'
        "</fonts>"
        '<fills count="4">'
        '<fill><patternFill patternType="none"/></fill>'
        '<fill><patternFill patternType="gray125"/></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FF0F294A"/></patternFill></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FFF8FAFC"/></patternFill></fill>'
        "</fills>"
        '<borders count="2">'
        "<border><left/><right/><top/><bottom/><diagonal/></border>"
        "<border>"
        '<left style="thin"><color rgb="FFE2E8F0"/></left>'
        '<right style="thin"><color rgb="FFE2E8F0"/></right>'
        '<top style="thin"><color rgb="FFE2E8F0"/></top>'
        '<bottom style="thin"><color rgb="FFE2E8F0"/></bottom>'
        "<diagonal/>"
        "</border>"
        "</borders>"
        '<cellStyleXfs count="1">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0"/>'
        "</cellStyleXfs>"
        '<cellXfs count="4">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="0" fontId="1" fillId="2" borderId="1" xfId="0" '
        'applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1">'
        '<alignment vertical="center" wrapText="1"/>'
        "</xf>"
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" '
        'applyBorder="1" applyAlignment="1">'
        '<alignment vertical="top" wrapText="1"/>'
        "</xf>"
        '<xf numFmtId="0" fontId="0" fillId="3" borderId="1" xfId="0" '
        'applyFill="1" applyBorder="1" applyAlignment="1">'
        '<alignment vertical="top" wrapText="1"/>'
        "</xf>"
        "</cellXfs>"
        '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
        "</styleSheet>"
    )


def build_xlsx_bytes(sheets: list[tuple[str, list[str], list[list[Any]]]]) -> bytes:
    """Build a multi-sheet `.xlsx` workbook in memory and return raw bytes."""
    if not sheets:
        sheets = [("Sheet1", ["Info"], [["No records"]])]

    used_titles: set[str] = set()
    normalized_sheets: list[tuple[str, list[str], list[list[Any]]]] = [
        (_sanitize_sheet_title(title, used_titles), headers, rows)
        for title, headers, rows in sheets
    ]

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        sheet_overrides = "".join(
            f'<Override PartName="/xl/worksheets/sheet{i}.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            for i in range(1, len(normalized_sheets) + 1)
        )
        content_types = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" '
            'ContentType="application/vnd.openxmlformats-officedocument.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/styles.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
            f"{sheet_overrides}"
            "</Types>"
        )
        zf.writestr("[Content_Types].xml", content_types.encode("utf-8"))

        root_rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" '
            'Type="http://schemas.openxmlformats.org/officeDocument/'
            '2006/relationships/officeDocument" '
            'Target="xl/workbook.xml"/>'
            "</Relationships>"
        )
        zf.writestr("_rels/.rels", root_rels.encode("utf-8"))

        sheets_xml = "".join(
            f'<sheet name="{escape(title)}" sheetId="{i}" r:id="rId{i}"/>'
            for i, (title, _, _) in enumerate(normalized_sheets, start=1)
        )
        workbook_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            f"<sheets>{sheets_xml}</sheets>"
            "</workbook>"
        )
        zf.writestr("xl/workbook.xml", workbook_xml.encode("utf-8"))

        wb_sheet_rels = "".join(
            f'<Relationship Id="rId{i}" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
            f'Target="worksheets/sheet{i}.xml"/>'
            for i in range(1, len(normalized_sheets) + 1)
        )
        styles_rel_id = len(normalized_sheets) + 1
        workbook_rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            f"{wb_sheet_rels}"
            f'<Relationship Id="rId{styles_rel_id}" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
            'Target="styles.xml"/>'
            "</Relationships>"
        )
        zf.writestr("xl/_rels/workbook.xml.rels", workbook_rels.encode("utf-8"))

        zf.writestr("xl/styles.xml", _build_styles_xml().encode("utf-8"))

        for i, (_, headers, rows) in enumerate(normalized_sheets, start=1):
            ws_xml = _build_worksheet_xml(headers, rows)
            zf.writestr(f"xl/worksheets/sheet{i}.xml", ws_xml.encode("utf-8"))

    return buf.getvalue()
