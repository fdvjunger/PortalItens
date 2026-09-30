import io
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet
from sqlalchemy.orm import Session

from app.services import spec_items_service


def _serialize_value(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value


def _write_data_sheet(ws: Worksheet, columns: list[str], rows: list[dict[str, Any]]) -> None:
    ws.append(columns)
    for cell in ws[1]:
        cell.font = Font(bold=True)

    for row in rows:
        ws.append([_serialize_value(row.get(col)) for col in columns])

    ws.freeze_panes = "A2"
    if ws.max_row >= 1 and ws.max_column >= 1:
        ws.auto_filter.ref = f"A1:{get_column_letter(ws.max_column)}{ws.max_row}"

    for idx, _ in enumerate(columns, start=1):
        ws.column_dimensions[get_column_letter(idx)].width = 18


def build_export_workbook(columns: list[str], rows: list[dict[str, Any]], *, sheet_title: str = "spec_items") -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = sheet_title
    _write_data_sheet(ws, columns, rows)

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer.getvalue()


def build_template_workbook(db: Session) -> bytes:
    metadata = spec_items_service.get_column_metadata(db)
    columns = [col["column_name"] for col in metadata]

    wb = Workbook()
    ws_items = wb.active
    ws_items.title = "spec_items"
    ws_items.append(columns)
    for cell in ws_items[1]:
        cell.font = Font(bold=True)
    ws_items.freeze_panes = "A2"

    ws_meta = wb.create_sheet("metadata")
    ws_meta.append(["column_name", "data_type", "required", "notes"])
    for cell in ws_meta[1]:
        cell.font = Font(bold=True)

    for col in metadata:
        required = "Não" if col["is_nullable"] else "Sim"
        notes = ""
        name = col["column_name"]
        if name == "cliente":
            notes = "Cliente do item. Pode ser NULL. Sem valor default."
        elif name == "id":
            notes = "Identificador único. Deixe vazio para gerar automaticamente na importação."
        elif name == "masterlist_id":
            notes = "Identificador da master list. Filtro e ordenação disponíveis na listagem."
        elif name == "face":
            notes = "Código da face (FF/RF/RTJ). Somente leitura enriquecida do catálogo; não inventar default."
        elif name == "face_description":
            notes = "Descrição da face (ex.: Face plana). Campo virtual de leitura."
        elif name == "face_label":
            notes = "Rótulo combinado (ex.: RF - Face com ressalto). Campo virtual de leitura."
        elif name == "item_description":
            notes = "Descrição técnica montada para UI/export. Inclui face apenas se existir."
        elif name == "sap_label":
            notes = "Códigos SAP vinculados (agregados, somente leitura)."
        elif name == "sap_codes_label":
            notes = "Lista de sap_codigo vinculados ao item de catálogo."
        elif name == "sap_descriptions_label":
            notes = "Descrições SAP agregadas."
        elif name == "sap_match_methods_label":
            notes = "Métodos de match SAP agregados."
        elif name == "sap_confidences_label":
            notes = "Confianças de match SAP agregadas."
        elif name == "sap_match_count":
            notes = "Quantidade de vínculos SAP para o item."
        elif name == "sap_best_confidence":
            notes = "Maior confiança entre os matches SAP."
        ws_meta.append([name, col["data_type"], required, notes])

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer.getvalue()

