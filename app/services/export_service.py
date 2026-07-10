"""CSV and JSON export service."""

from __future__ import annotations

import csv
import json
import shutil
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Iterable, Optional, Union
from xml.sax.saxutils import escape

from config.settings import settings
from app.models.lead import EnrichedLead, SearchQuery
from app.utils.text_cleaner import slugify


class ExportService:
    """Export final leads into data/output."""

    csv_delimiter = ";"

    csv_columns = [
        "data_origin",
        "name",
        "city",
        "niche",
        "contact_action",
        "contact_channel",
        "contact_value",
        "website",
        "instagram",
        "telegram",
        "email",
        "google_maps_url",
        "address",
        "rating",
        "reviews_count",
        "relevance",
        "lead_score",
        "lead_quality",
        "source",
        "status",
    ]

    def __init__(self, output_dir: Optional[Union[str, Path]] = None) -> None:
        self.output_dir = Path(output_dir or settings.output_dir)

    column_labels = {
        "data_origin": "Тип даних",
        "name": "Назва бізнесу",
        "city": "Місто",
        "niche": "Ніша",
        "contact_action": "Що робити",
        "contact_channel": "Канал",
        "contact_value": "Контакт",
        "website": "Сайт",
        "instagram": "Instagram",
        "telegram": "Telegram",
        "email": "Email",
        "google_maps_url": "Google Maps",
        "address": "Адреса",
        "rating": "Рейтинг",
        "reviews_count": "Відгуки",
        "relevance": "Релевантність",
        "lead_score": "Оцінка",
        "lead_quality": "Якість",
        "source": "Джерело",
        "status": "Статус",
    }

    column_widths = {
        "data_origin": 14,
        "name": 34,
        "city": 16,
        "niche": 22,
        "contact_action": 26,
        "contact_channel": 16,
        "contact_value": 34,
        "website": 38,
        "instagram": 34,
        "telegram": 30,
        "email": 30,
        "google_maps_url": 42,
        "address": 38,
        "rating": 10,
        "reviews_count": 12,
        "relevance": 14,
        "lead_score": 10,
        "lead_quality": 12,
        "source": 16,
        "status": 12,
    }

    def export(self, leads: Iterable[EnrichedLead], query: SearchQuery) -> tuple[Path, Path, Optional[Path]]:
        """Write CSV, JSON, and XLSX next to each other and return their paths."""
        self.output_dir.mkdir(parents=True, exist_ok=True)
        stem = self._build_stem(query)
        csv_path = self.output_dir / f"{stem}.csv"
        json_path = self.output_dir / f"{stem}.json"
        xlsx_path = self.output_dir / f"{stem}.xlsx"
        lead_list = list(leads)
        self.export_csv(lead_list, str(csv_path))
        self.export_json(lead_list, json_path)
        exported_xlsx = self.export_xlsx(lead_list, xlsx_path)
        self._write_latest_files(csv_path, json_path, exported_xlsx)
        return csv_path, json_path, exported_xlsx

    def write_status(self, query: SearchQuery, message: str) -> Path:
        """Write a clear status file when no real export was created."""
        self.output_dir.mkdir(parents=True, exist_ok=True)
        status_path = self.output_dir / "LAST_RESULT_STATUS.txt"
        status_path.write_text(
            "\n".join(
                [
                    "LeadFinder: результат не створено",
                    f"Причина: {message}",
                    f"Джерело: {query.source}",
                    f"Місто: {query.city}",
                    f"Ніша: {query.niche}",
                    "",
                    "Це нормально: програма більше не підставляє тестові mock-дані замість реальних.",
                    "Змініть запит, перевірте SERPAPI_API_KEY або запустіть тестовий режим mock окремо.",
                ]
            ),
            encoding="utf-8",
        )
        return status_path

    def export_csv(self, leads: Iterable[EnrichedLead], output_path: str) -> Path:
        """Write leads to CSV using the required column order."""
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=self.csv_columns, delimiter=self.csv_delimiter)
            writer.writeheader()
            for lead in leads:
                row = self._export_row(lead)
                writer.writerow({column: row.get(column, "") for column in self.csv_columns})
        return path

    def export_json(self, leads: Iterable[EnrichedLead], output_path: Path) -> Path:
        """Write full lead data to JSON for debugging and review."""
        output_path.parent.mkdir(parents=True, exist_ok=True)
        payload = [lead.to_dict() for lead in leads]
        output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return output_path

    def export_xlsx(self, leads: Iterable[EnrichedLead], output_path: Path) -> Optional[Path]:
        """Write a formatted Excel workbook with readable column widths."""
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Alignment, Font, PatternFill
            from openpyxl.utils import get_column_letter
        except ImportError:
            return self._export_xlsx_minimal(leads, output_path)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Leads"
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = f"A1:{get_column_letter(len(self.csv_columns))}1"

        header_fill = PatternFill("solid", fgColor="1F4E78")
        header_font = Font(color="FFFFFF", bold=True)
        hyperlink_font = Font(color="0563C1", underline="single")
        header_alignment = Alignment(wrap_text=True, vertical="top")
        body_alignment = Alignment(wrap_text=True, vertical="top")
        hyperlink_columns = {"contact_value", "website", "instagram", "telegram", "email", "google_maps_url"}

        for column_index, column_name in enumerate(self.csv_columns, start=1):
            cell = sheet.cell(row=1, column=column_index, value=self.column_labels.get(column_name, column_name))
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = header_alignment
            width = self.column_widths.get(column_name, 18)
            sheet.column_dimensions[get_column_letter(column_index)].width = width

        for row_index, lead in enumerate(leads, start=2):
            row = self._export_row(lead)
            for column_index, column_name in enumerate(self.csv_columns, start=1):
                value = row.get(column_name, "")
                cell = sheet.cell(row=row_index, column=column_index, value=value)
                cell.alignment = body_alignment
                if column_name in hyperlink_columns and value:
                    target = str(row.get("contact_url") or value) if column_name == "contact_value" else str(value)
                    cell.hyperlink = self._hyperlink_target(column_name, target)
                    cell.font = hyperlink_font
            sheet.row_dimensions[row_index].height = 44

        workbook.save(output_path)
        return output_path

    def _export_xlsx_minimal(self, leads: Iterable[EnrichedLead], output_path: Path) -> Path:
        """Write a formatted XLSX using only the Python standard library."""
        output_path.parent.mkdir(parents=True, exist_ok=True)
        rows = []
        header = [self.column_labels.get(column, column) for column in self.csv_columns]
        rows.append(header)
        for lead in leads:
            row = self._export_row(lead)
            rows.append([row.get(column, "") for column in self.csv_columns])

        worksheet_xml = self._worksheet_xml(rows)
        with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("[Content_Types].xml", self._content_types_xml())
            archive.writestr("_rels/.rels", self._root_rels_xml())
            archive.writestr("xl/workbook.xml", self._workbook_xml())
            archive.writestr("xl/_rels/workbook.xml.rels", self._workbook_rels_xml())
            archive.writestr("xl/styles.xml", self._styles_xml())
            archive.writestr("xl/worksheets/sheet1.xml", worksheet_xml)
        return output_path

    def _worksheet_xml(self, rows: list[list[object]]) -> str:
        columns_xml = []
        for index, column_name in enumerate(self.csv_columns, start=1):
            width = self.column_widths.get(column_name, 18)
            columns_xml.append(f'<col min="{index}" max="{index}" width="{width}" customWidth="1"/>')

        row_xml = []
        for row_index, row in enumerate(rows, start=1):
            height = 28 if row_index == 1 else 48
            cells_xml = []
            for column_index, value in enumerate(row, start=1):
                cell_ref = f"{self._column_letter(column_index)}{row_index}"
                style_id = 1 if row_index == 1 else 2
                text = escape("" if value is None else str(value))
                cells_xml.append(
                    f'<c r="{cell_ref}" t="inlineStr" s="{style_id}"><is><t xml:space="preserve">{text}</t></is></c>'
                )
            row_xml.append(f'<row r="{row_index}" ht="{height}" customHeight="1">{"".join(cells_xml)}</row>')

        last_col = self._column_letter(len(self.csv_columns))
        last_row = max(1, len(rows))
        return f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
 xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
 <sheetViews>
  <sheetView workbookViewId="0">
   <pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>
  </sheetView>
 </sheetViews>
 <cols>{''.join(columns_xml)}</cols>
 <sheetData>{''.join(row_xml)}</sheetData>
 <autoFilter ref="A1:{last_col}{last_row}"/>
</worksheet>'''

    @staticmethod
    def _content_types_xml() -> str:
        return '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
 <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
 <Default Extension="xml" ContentType="application/xml"/>
 <Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
 <Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
 <Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>
</Types>'''

    @staticmethod
    def _root_rels_xml() -> str:
        return '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>'''

    @staticmethod
    def _workbook_xml() -> str:
        return '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
 xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
 <sheets>
  <sheet name="Leads" sheetId="1" r:id="rId1"/>
 </sheets>
</workbook>'''

    @staticmethod
    def _workbook_rels_xml() -> str:
        return '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
 <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>'''

    @staticmethod
    def _styles_xml() -> str:
        return '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
 <fonts count="2">
  <font><sz val="11"/><name val="Calibri"/></font>
  <font><b/><color rgb="FFFFFFFF"/><sz val="11"/><name val="Calibri"/></font>
 </fonts>
 <fills count="3">
  <fill><patternFill patternType="none"/></fill>
  <fill><patternFill patternType="gray125"/></fill>
  <fill><patternFill patternType="solid"><fgColor rgb="FF1F4E78"/><bgColor indexed="64"/></patternFill></fill>
 </fills>
 <borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>
 <cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
 <cellXfs count="3">
  <xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
  <xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf>
  <xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf>
 </cellXfs>
 <cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>
</styleSheet>'''

    def _write_latest_files(self, csv_path: Path, json_path: Path, xlsx_path: Optional[Path]) -> None:
        self._copy_latest(csv_path, self.output_dir / "LAST_RESULT.csv")
        self._copy_latest(json_path, self.output_dir / "LAST_RESULT.json")
        if xlsx_path is not None:
            self._copy_latest(xlsx_path, self.output_dir / "LAST_RESULT.xlsx")

    def _copy_latest(self, source_path: Path, target_path: Path) -> None:
        try:
            shutil.copy2(source_path, target_path)
        except PermissionError:
            warning_path = self.output_dir / "LAST_RESULT_COPY_WARNING.txt"
            warning_path.write_text(
                "\n".join(
                    [
                        "LeadFinder не зміг оновити швидкий файл LAST_RESULT.",
                        f"Файл зайнятий іншою програмою: {target_path}",
                        f"Новий результат цього запуску створено тут: {source_path}",
                        "Закрий Excel з LAST_RESULT і запусти пошук ще раз, якщо хочеш оновити швидкий файл.",
                    ]
                ),
                encoding="utf-8",
            )

    @staticmethod
    def _export_row(lead: EnrichedLead) -> dict:
        row = lead.to_dict()
        row["pain_points"] = "; ".join(row.get("pain_points") or [])
        return row

    @staticmethod
    def _hyperlink_target(column_name: str, value: str) -> str:
        if column_name == "email" and not value.startswith("mailto:"):
            return f"mailto:{value}"
        if value.startswith(("http://", "https://", "mailto:", "tel:")):
            return value
        return f"https://{value}"

    @staticmethod
    def _build_stem(query: SearchQuery) -> str:
        date = datetime.now().strftime("%Y%m%d_%H%M%S")
        parts = ["leads", slugify(query.source, "source")]
        for value in (query.city, query.niche):
            slug = slugify(value, "")
            if slug:
                parts.append(slug)
        parts.append(date)
        return "_".join(parts)

    @staticmethod
    def _column_letter(index: int) -> str:
        letters = ""
        while index:
            index, remainder = divmod(index - 1, 26)
            letters = chr(65 + remainder) + letters
        return letters
