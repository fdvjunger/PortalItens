"""Campos de identidade técnica vs ocorrência da spec."""

from decimal import Decimal
from typing import Any

TECHNICAL_IDENTITY_FIELDS = frozenset(
    {
        "item_type",
        "short_code",
        "nps",
        "schedule",
        "geometric_standard",
        "material_description",
        "has_nace",
        "end_conn_1",
        "end_conn_2",
        "mds",
        "rating",
        "pipe_seam_type",
        "face",
        "dn_mm",
        "od_mm",
        "wall_thk_mm",
        "id_mm",
        "weight",
        "weight_unit",
        "weight_basis",
        "dm_ex",
        "area_m2_per_m",
        "sch_mm",
        "radius",
    }
)

OCCURRENCE_FIELDS = frozenset(
    {
        "spec_id",
        "source_page",
        "eds_vds",
        "notes",
        "nps_polegadas",
        "item_key",
        "sort_order",
        "is_active",
        "nps_table_col_index",
        "nps_raw",
        "nps_row_raw_cells_json",
        "nps_table",
        "half_od_mm",
        "weight_source_file",
        "weight_source_sheet",
        "weight_source_row",
        "weight_match_method",
        "weight_match_confidence",
        "alterDataID",
        "masterlist_id",
        "legacy_r",
        "cliente",
        "r",
    }
)

CURVE_ITEM_TYPE_MARKERS = ("LR", "SR", "RETURN", "ELL", "ELBOW", "CURVE", "BEND")

# Famílias em que face (FF/RF/RTJ) diferencia o item técnico no catálogo.
FACE_ITEM_TYPE_MARKERS = (
    "FLANGE",
    "PADDLE BLANK",
    "SPECTACLE BLANK",
    "SPECTABLE BLANK",
    "BLEED RING",
)


def normalize_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text or text.upper() in {"NULL", "NONE", "N/A", "NA"}:
        return None
    return text.upper()


def normalize_decimal(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, Decimal):
        return format(value.normalize(), "f")
    text = str(value).strip().replace(",", ".")
    if not text:
        return None
    try:
        return format(Decimal(text).normalize(), "f")
    except Exception:
        return text.upper()


def normalize_bool(value: Any) -> str:
    if value is None:
        return "0"
    if isinstance(value, bool):
        return "1" if value else "0"
    text = str(value).strip().lower()
    if text in {"1", "true", "yes", "sim", "s"}:
        return "1"
    return "0"


def include_radius_in_identity(item_type: str | None) -> bool:
    if not item_type:
        return False
    upper = item_type.upper()
    return any(marker in upper for marker in CURVE_ITEM_TYPE_MARKERS)


def include_face_in_identity(item_type: str | None) -> bool:
    if not item_type:
        return False
    upper = str(item_type).strip().upper()
    return any(marker in upper for marker in FACE_ITEM_TYPE_MARKERS)


def alterdata_optional_for_item_type(item_type: str | None) -> bool:
    """AlterData específico por face: ausência não indica cadastro incompleto nessas famílias."""
    return include_face_in_identity(item_type)


def face_identity_sql(item_type_expr: str = "it.item_type") -> str:
    """Condição SQL: item_type usa face na identidade técnica."""
    normalized = f"UPPER(LTRIM(RTRIM(CAST({item_type_expr} AS VARCHAR(1000)))))"
    matches = " OR ".join(f"{normalized} LIKE '%{marker}%'" for marker in FACE_ITEM_TYPE_MARKERS)
    return f"({matches})"


def format_face_label(face: Any, description: Any = None) -> str | None:
    """Monta label 'RF - Face com ressalto'. Não inventa face quando ausente."""
    code = normalize_text(face)
    if not code:
        return None
    desc = str(description).strip() if description is not None else ""
    if not desc or desc.upper() in {"NULL", "NONE", "N/A", "NA"}:
        return code
    return f"{code} - {desc}"


def build_item_technical_description(payload: dict[str, Any]) -> str | None:
    """
    Descrição técnica legível para UI.
    Inclui face apenas quando preenchida (nunca 'NULL').
    """
    parts: list[str] = []

    def _add(value: Any) -> None:
        if value is None:
            return
        text = str(value).strip()
        if not text or text.upper() in {"NULL", "NONE", "N/A", "NA"}:
            return
        parts.append(text)

    _add(payload.get("item_type"))
    nps = payload.get("nps_polegadas") or payload.get("nps")
    if nps is not None and str(nps).strip():
        nps_text = str(nps).strip()
        if not nps_text.endswith('"') and normalize_decimal(nps) is not None:
            nps_text = f'{nps_text}"'
        _add(nps_text)
    schedule = payload.get("schedule")
    if schedule is not None and str(schedule).strip():
        sch = str(schedule).strip()
        _add(sch if sch.upper().startswith("SCH") else f"SCH {sch}")
    _add(payload.get("geometric_standard"))
    _add(payload.get("material_description"))
    if normalize_bool(payload.get("has_nace")) == "1":
        parts.append("NACE")
    face_label = format_face_label(payload.get("face") or payload.get("face_code"), payload.get("face_description"))
    if face_label:
        # Na descrição técnica usa só o código (FF/RF/RTJ), mais compacto.
        face_code = normalize_text(payload.get("face") or payload.get("face_code"))
        if face_code:
            parts.append(face_code)
    end1 = normalize_text(payload.get("end_conn_1"))
    end2 = normalize_text(payload.get("end_conn_2"))
    if end1 and end2 and end1 != end2:
        parts.append(f"{end1}/{end2}")
    elif end1 or end2:
        parts.append(end1 or end2 or "")
    _add(payload.get("rating"))
    _add(payload.get("mds"))

    return " ".join(parts) if parts else None


def build_canonical_item_key(payload: dict[str, Any]) -> str:
    item_type = normalize_text(payload.get("item_type"))
    parts: list[str] = []

    ordered_fields = [
        "item_type",
        "short_code",
        "nps",
        "schedule",
        "geometric_standard",
        "material_description",
        "has_nace",
        "end_conn_1",
        "end_conn_2",
        "mds",
        "rating",
        "pipe_seam_type",
        "dn_mm",
        "od_mm",
        "wall_thk_mm",
        "id_mm",
        "weight",
        "weight_unit",
        "weight_basis",
        "dm_ex",
        "area_m2_per_m",
        "sch_mm",
    ]

    for field in ordered_fields:
        raw = payload.get(field)
        if field == "has_nace":
            parts.append(f"{field}={normalize_bool(raw)}")
        elif field in {"nps", "dn_mm", "od_mm", "wall_thk_mm", "id_mm", "weight", "dm_ex", "area_m2_per_m", "sch_mm"}:
            parts.append(f"{field}={normalize_decimal(raw) or ''}")
        else:
            parts.append(f"{field}={normalize_text(raw) or ''}")

    if include_radius_in_identity(item_type):
        parts.append(f"radius={normalize_decimal(payload.get('radius')) or ''}")

    if include_face_in_identity(item_type):
        face_value = payload.get("face") or payload.get("face_code")
        parts.append(f"face={normalize_text(face_value) or ''}")

    return "|".join(parts)
