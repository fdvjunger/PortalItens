"""Enriquecimento de itens com SAP IDs agregados (catalog_item_sap_ids)."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from sqlalchemy import bindparam, text
from sqlalchemy.orm import Session

from app.core.db_schema import get_db_schema_config

SAP_ENRICHED_FIELDS = (
    "sap_ids",
    "sap_codes",
    "sap_descriptions",
    "sap_match_methods",
    "sap_match_confidences",
    "sap_label",
    "sap_codes_label",
    "sap_descriptions_label",
    "sap_match_methods_label",
    "sap_confidences_label",
    "sap_match_count",
    "sap_best_confidence",
)


def _tables() -> dict[str, str]:
    cfg = get_db_schema_config()
    schema = cfg.get("schema") or "public"
    return {
        "sci": cfg.get("spec_catalog_items_table") or f"{schema}.spec_catalog_items",
        "sap": f"{schema}.catalog_item_sap_ids",
    }


def _empty_sap_payload() -> dict[str, Any]:
    return {
        "sap_ids": [],
        "sap_codes": [],
        "sap_descriptions": [],
        "sap_match_methods": [],
        "sap_match_confidences": [],
        "sap_label": None,
        "sap_codes_label": None,
        "sap_descriptions_label": None,
        "sap_match_methods_label": None,
        "sap_confidences_label": None,
        "sap_match_count": 0,
        "sap_best_confidence": None,
    }


def _join_unique(values: list[Any], sep: str = ", ") -> str | None:
    cleaned: list[str] = []
    seen: set[str] = set()
    for value in values:
        if value is None:
            continue
        text_value = str(value).strip()
        if not text_value or text_value in seen:
            continue
        seen.add(text_value)
        cleaned.append(text_value)
    return sep.join(cleaned) if cleaned else None


def _rows_to_sap_payload(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if not rows:
        return _empty_sap_payload()

    ids: list[str] = []
    codes: list[str] = []
    descriptions: list[str] = []
    methods: list[str] = []
    confidences: list[float] = []

    for row in rows:
        ident = row.get("sap_identificador")
        if ident:
            ids.append(str(ident).strip())
        code = row.get("sap_codigo")
        if code:
            codes.append(str(code).strip())
        description = row.get("sap_ds_material_port") or row.get("sap_ds_material")
        if description:
            descriptions.append(str(description).strip())
        method = row.get("match_method")
        if method:
            methods.append(str(method).strip())
        confidence = row.get("match_confidence")
        if confidence is not None:
            confidences.append(float(confidence))

    best_confidence = max(confidences) if confidences else None
    codes_label = _join_unique(codes)
    ids_label = _join_unique(ids)

    return {
        "sap_ids": ids,
        "sap_codes": codes,
        "sap_descriptions": descriptions,
        "sap_match_methods": methods,
        "sap_match_confidences": confidences,
        "sap_match_count": len(rows),
        "sap_best_confidence": best_confidence,
        "sap_codes_label": codes_label,
        "sap_label": codes_label or ids_label,
        "sap_descriptions_label": _join_unique(descriptions),
        "sap_match_methods_label": _join_unique(methods),
        "sap_confidences_label": _join_unique([f"{value:g}" for value in confidences]),
    }


def occurrence_sap_exists_sql(source_alias: str, like_op: str) -> str:
    tables = _tables()
    return f"""EXISTS (
        SELECT 1
        FROM {tables['sci']} sci_sap
        JOIN {tables['sap']} sap ON sap.catalog_item_id = sci_sap.catalog_item_id
        WHERE sci_sap.legacy_spec_item_id = {source_alias}.id
          AND (
            sap.sap_identificador {like_op} :filter_sap
            OR sap.sap_codigo {like_op} :filter_sap
            OR sap.sap_ds_material {like_op} :filter_sap
            OR sap.sap_ds_material_port {like_op} :filter_sap
            OR sap.match_method {like_op} :filter_sap
          )
    )"""


def catalog_item_sap_exists_sql(catalog_alias: str, like_op: str, bind_name: str = "catalog_filter_sap") -> str:
    tables = _tables()
    return f"""EXISTS (
        SELECT 1
        FROM {tables['sap']} sap
        WHERE sap.catalog_item_id = {catalog_alias}.id
          AND (
            sap.sap_identificador {like_op} :{bind_name}
            OR sap.sap_codigo {like_op} :{bind_name}
            OR sap.sap_ds_material {like_op} :{bind_name}
            OR sap.sap_ds_material_port {like_op} :{bind_name}
            OR sap.match_method {like_op} :{bind_name}
          )
    )"""


def catalog_item_has_sap_sql(catalog_alias: str = "ci") -> str:
    tables = _tables()
    return f"""EXISTS (
        SELECT 1
        FROM {tables['sap']} sap
        WHERE sap.catalog_item_id = {catalog_alias}.id
    )"""


def enrich_occurrences_with_sap(db: Session, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not items:
        return items

    ids = [int(item["id"]) for item in items if item.get("id") is not None]
    if not ids:
        for item in items:
            item.update(_empty_sap_payload())
        return items

    tables = _tables()
    try:
        rows = db.execute(
            text(
                f"""
                SELECT
                    sci.legacy_spec_item_id AS occurrence_id,
                    sap.sap_identificador,
                    sap.sap_codigo,
                    sap.sap_ds_material,
                    sap.sap_ds_material_port,
                    sap.match_method,
                    sap.match_confidence,
                    sap.is_preferred
                FROM {tables['sci']} sci
                JOIN {tables['sap']} sap ON sap.catalog_item_id = sci.catalog_item_id
                WHERE sci.legacy_spec_item_id IN :ids
                ORDER BY
                    sci.legacy_spec_item_id,
                    sap.is_preferred DESC NULLS LAST,
                    sap.match_confidence DESC NULLS LAST,
                    sap.id
                """
            ).bindparams(bindparam("ids", expanding=True)),
            {"ids": ids},
        ).mappings().all()
    except Exception:
        for item in items:
            item.update(_empty_sap_payload())
        return items

    grouped: dict[int, list[dict[str, Any]]] = {}
    for row in rows:
        occurrence_id = int(row["occurrence_id"])
        grouped.setdefault(occurrence_id, []).append(dict(row))

    for item in items:
        payload = _rows_to_sap_payload(grouped.get(int(item["id"]), []))
        item.update(payload)

    return items


def enrich_catalog_items_with_sap(
    db: Session,
    items: list[dict[str, Any]],
    *,
    id_field: str = "catalog_item_id",
) -> list[dict[str, Any]]:
    if not items:
        return items

    ids = [int(item[id_field]) for item in items if item.get(id_field) is not None]
    if not ids:
        for item in items:
            item.update(_empty_sap_payload())
        return items

    tables = _tables()
    try:
        rows = db.execute(
            text(
                f"""
                SELECT
                    sap.catalog_item_id,
                    sap.sap_identificador,
                    sap.sap_codigo,
                    sap.sap_ds_material,
                    sap.sap_ds_material_port,
                    sap.match_method,
                    sap.match_confidence,
                    sap.is_preferred
                FROM {tables['sap']} sap
                WHERE sap.catalog_item_id IN :ids
                ORDER BY
                    sap.catalog_item_id,
                    sap.is_preferred DESC NULLS LAST,
                    sap.match_confidence DESC NULLS LAST,
                    sap.id
                """
            ).bindparams(bindparam("ids", expanding=True)),
            {"ids": ids},
        ).mappings().all()
    except Exception:
        for item in items:
            item.update(_empty_sap_payload())
        return items

    grouped: dict[int, list[dict[str, Any]]] = {}
    for row in rows:
        catalog_item_id = int(row["catalog_item_id"])
        grouped.setdefault(catalog_item_id, []).append(dict(row))

    for item in items:
        key = int(item[id_field]) if item.get(id_field) is not None else None
        payload = _rows_to_sap_payload(grouped.get(key, []) if key is not None else [])
        item.update(payload)

    return items


def serialize_sap_for_export(item: dict[str, Any], column: str) -> Any:
    if column == "sap_label":
        return item.get("sap_label") or item.get("sap_codes_label")
    if column in SAP_ENRICHED_FIELDS:
        value = item.get(column)
        if isinstance(value, list):
            if column == "sap_match_confidences":
                return ", ".join(f"{v:g}" for v in value) if value else None
            return ", ".join(str(v) for v in value) if value else None
        return value
    return item.get(column)
