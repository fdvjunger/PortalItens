from typing import Any

from sqlalchemy import bindparam, text
from sqlalchemy.orm import Session

from app.core.db_schema import get_db_schema_config, read_source_sql
from app.services.dashboard_productivity import (
    EXCLUDED_ITEM_TYPE_MARKERS,
    PRODUCTIVE_DASHBOARD_NOTE,
    and_condition,
    append_productive_exclusion,
    parse_include_external_items,
)
from app.services.catalog_identity import (
    build_item_technical_description,
    face_identity_sql,
    format_face_label,
)
from app.services.catalog_sap_enrichment import (
    SAP_ENRICHED_FIELDS,
    catalog_item_has_sap_sql,
    catalog_item_sap_exists_sql,
    enrich_catalog_items_with_sap,
    enrich_occurrences_with_sap,
    occurrence_sap_exists_sql,
    serialize_sap_for_export,
)
from app.services.catalog_item_upsert_service import (
    CatalogUpsertError,
    deactivate_spec_occurrence,
    upsert_spec_item_from_flat_payload,
)
from app.utils.sql_utils import (
    bool_false_sql,
    bool_true_sql,
    information_schema_table_filter,
    like_operator,
    quote_identifier,
    read_object_name_for_metadata,
)

GLOBAL_SEARCH_COLUMNS = [
    "cliente",
    "item_type",
    "short_code",
    "schedule",
    "geometric_standard",
    "end_conn_1",
    "end_conn_2",
    "material_description",
    "mds",
    "rating",
    "notes",
    "nps_polegadas",
    "item_key",
    "alterDataID",
    "masterlist_id",
]

INTEGER_FILTER_COLUMNS = frozenset({"spec_id", "masterlist_id"})

FILTERABLE_COLUMNS = [
    "cliente",
    "item_type",
    "short_code",
    "schedule",
    "material_description",
    "mds",
    "spec_id",
    "masterlist_id",
    "has_nace",
    "rating",
    "face",
    "sap",
]

QUALITY_FILTER_FIELDS = (
    "has_weight",
    "has_alterdata",
    "has_paint_area",
    "has_material",
)

FACE_ENRICHED_FIELDS = ("face", "face_description", "face_label", "item_description")
VIRTUAL_ENRICHED_FIELDS = FACE_ENRICHED_FIELDS + SAP_ENRICHED_FIELDS


def _read_from() -> str:
    return read_source_sql()


def _use_catalog_writes() -> bool:
    return bool(get_db_schema_config()["use_catalog_writes"])


def get_column_metadata(db: Session) -> list[dict[str, Any]]:
    schema_filter, schema_value = information_schema_table_filter()
    object_name = read_object_name_for_metadata()
    query = text(
        f"""
        SELECT column_name, data_type, is_nullable, ordinal_position,
               numeric_precision, numeric_scale
        FROM information_schema.columns
        WHERE {schema_filter}
          AND table_name = :table_name
        ORDER BY ordinal_position
        """
    )
    rows = db.execute(query, {"table_schema": schema_value, "table_name": object_name}).mappings().all()
    columns = [
        {
            "column_name": row["column_name"],
            "data_type": row["data_type"],
            "is_nullable": row["is_nullable"] in {"YES", "yes", True},
            "ordinal_position": row["ordinal_position"],
            "numeric_precision": row.get("numeric_precision"),
            "numeric_scale": row.get("numeric_scale"),
        }
        for row in rows
    ]

    # Campos enriquecidos via catalog_faces (não existem em spec_items flat).
    next_pos = max((col["ordinal_position"] for col in columns), default=0) + 1
    existing = {col["column_name"] for col in columns}
    for name in VIRTUAL_ENRICHED_FIELDS:
        if name in existing:
            continue
        columns.append(
            {
                "column_name": name,
                "data_type": "text",
                "is_nullable": True,
                "ordinal_position": next_pos,
                "numeric_precision": None,
                "numeric_scale": None,
            }
        )
        next_pos += 1
    return columns


def get_valid_column_names(db: Session) -> list[str]:
    # Colunas reais da fonte (ordenação/SQL); campos enriquecidos ficam só na metadata da API.
    return [
        col["column_name"]
        for col in get_column_metadata(db)
        if col["column_name"] not in VIRTUAL_ENRICHED_FIELDS
    ]


def validate_sort_column(sort_by: str | None, valid_columns: list[str]) -> str:
    if not sort_by:
        return "id"
    if sort_by not in valid_columns:
        raise ValueError(f"Coluna de ordenaÃ§Ã£o invÃ¡lida: {sort_by}")
    return sort_by


def _is_blank_sql(column: str) -> str:
    quoted = quote_identifier(column)
    return f"({quoted} IS NULL OR LTRIM(RTRIM(CAST({quoted} AS VARCHAR(1000)))) = '')"


def _quality_filter_sql(field: str, value: str) -> str | None:
    normalized = str(value).lower()
    if normalized not in {"true", "false", "1", "0", "yes", "no"}:
        return None
    positive = normalized in {"true", "1", "yes"}

    if field == "has_weight":
        weight = quote_identifier("weight")
        return f"({weight} IS NOT NULL AND {weight} <> 0)" if positive else f"({weight} IS NULL OR {weight} = 0)"
    if field == "has_alterdata":
        col = quote_identifier("alterDataID")
        blank = _is_blank_sql("alterDataID")
        return f"NOT {blank}" if positive else blank
    if field == "has_paint_area":
        area = quote_identifier("area_m2_per_m")
        return f"({area} IS NOT NULL)" if positive else f"({area} IS NULL)"
    if field == "has_material":
        blank = _is_blank_sql("material_description")
        return f"NOT {blank}" if positive else blank
    return None


def _build_filters(
    params: dict[str, Any],
    valid_columns: list[str],
) -> tuple[str, dict[str, Any]]:
    conditions: list[str] = []
    bind: dict[str, Any] = {}
    like_op = like_operator()

    global_search = params.get("global_search")
    if global_search:
        search_clauses = []
        for idx, column in enumerate(GLOBAL_SEARCH_COLUMNS):
            if column not in valid_columns:
                continue
            param_name = f"gs_{idx}"
            search_clauses.append(f"{quote_identifier(column)} {like_op} :{param_name}")
            bind[param_name] = f"%{global_search}%"
        if search_clauses:
            conditions.append("(" + " OR ".join(search_clauses) + ")")

    for column in FILTERABLE_COLUMNS:
        value = params.get(column)
        if value is None or value == "":
            continue
        # face é virtual (enrich via catalog_faces); demais exigem coluna na fonte.
        if column not in ("face", "sap") and column not in valid_columns:
            continue

        if column == "has_nace":
            if str(value).lower() in {"true", "1", "yes"}:
                conditions.append(f"{quote_identifier(column)} IS {bool_true_sql()}")
            elif str(value).lower() in {"false", "0", "no"}:
                conditions.append(f"{quote_identifier(column)} IS {bool_false_sql()}")
            continue

        if column in INTEGER_FILTER_COLUMNS:
            conditions.append(f"{quote_identifier(column)} = :filter_{column}")
            bind[f"filter_{column}"] = int(value)
            continue

        if column == "face":
            cfg = get_db_schema_config()
            schema = cfg.get("schema") or "public"
            sci = cfg.get("spec_catalog_items_table") or f"{schema}.spec_catalog_items"
            ci = cfg.get("catalog_items_table") or f"{schema}.catalog_items"
            faces = f"{schema}.catalog_faces"
            source_alias = _read_from()
            conditions.append(
                f"""EXISTS (
                    SELECT 1
                    FROM {sci} sci_face
                    JOIN {ci} ci_face ON ci_face.id = sci_face.catalog_item_id
                    JOIN {faces} cf_face ON cf_face.id = ci_face.face_id
                    WHERE sci_face.legacy_spec_item_id = {source_alias}.id
                      AND UPPER(LTRIM(RTRIM(cf_face.face))) = :filter_face
                )"""
            )
            bind["filter_face"] = str(value).strip().upper()
            continue

        if column == "sap":
            source_alias = _read_from()
            conditions.append(occurrence_sap_exists_sql(source_alias, like_op))
            bind["filter_sap"] = f"%{value}%"
            continue

        conditions.append(f"{quote_identifier(column)} {like_op} :filter_{column}")
        bind[f"filter_{column}"] = f"%{value}%"

    for quality_field in QUALITY_FILTER_FIELDS:
        quality_value = params.get(quality_field)
        if not quality_value:
            continue
        clause = _quality_filter_sql(quality_field, quality_value)
        if clause:
            conditions.append(clause)

    where_clause = ""
    if conditions:
        where_clause = "WHERE " + " AND ".join(conditions)

    return where_clause, bind


def _pagination_clause() -> str:
    dialect = get_db_schema_config()["dialect"]
    if dialect == "mssql":
        return "OFFSET :offset ROWS FETCH NEXT :limit ROWS ONLY"
    return "LIMIT :limit OFFSET :offset"


def _enrich_items_with_face(db: Session, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Anexa face/face_description/face_label/item_description via catalog_faces (somente leitura)."""
    if not items:
        return items

    ids = [int(item["id"]) for item in items if item.get("id") is not None]
    if not ids:
        return items

    cfg = get_db_schema_config()
    schema = cfg.get("schema") or "public"
    sci = cfg.get("spec_catalog_items_table") or f"{schema}.spec_catalog_items"
    ci = cfg.get("catalog_items_table") or f"{schema}.catalog_items"
    faces = f"{schema}.catalog_faces"

    try:
        rows = db.execute(
            text(
                f"""
                SELECT
                    sci.legacy_spec_item_id AS occurrence_id,
                    cf.face AS face,
                    cf.description AS face_description
                FROM {sci} sci
                JOIN {ci} ci ON ci.id = sci.catalog_item_id
                LEFT JOIN {faces} cf ON cf.id = ci.face_id
                WHERE sci.legacy_spec_item_id IN :ids
                """
            ).bindparams(bindparam("ids", expanding=True)),
            {"ids": ids},
        ).mappings().all()
    except Exception:
        # Sem vínculo catálogo/face: ainda monta descrição técnica sem face.
        for item in items:
            item.setdefault("face", None)
            item.setdefault("face_description", None)
            item.setdefault("face_label", None)
            item["item_description"] = build_item_technical_description(item)
        return items

    by_id: dict[int, dict[str, Any]] = {}
    for row in rows:
        occurrence_id = int(row["occurrence_id"])
        face = row.get("face")
        face_description = row.get("face_description")
        by_id[occurrence_id] = {
            "face": face,
            "face_description": face_description,
            "face_label": format_face_label(face, face_description),
        }

    for item in items:
        enrichment = by_id.get(int(item["id"]), {})
        item["face"] = enrichment.get("face")
        item["face_description"] = enrichment.get("face_description")
        item["face_label"] = enrichment.get("face_label")
        item["item_description"] = build_item_technical_description(item)

    return items


def _enrich_items(db: Session, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    items = _enrich_items_with_face(db, items)
    return enrich_occurrences_with_sap(db, items)


def list_spec_items(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 50,
    sort_by: str | None = "id",
    sort_dir: str = "asc",
    **filters: Any,
) -> dict[str, Any]:
    valid_columns = get_valid_column_names(db)
    sort_column = validate_sort_column(sort_by, valid_columns)
    direction = "DESC" if sort_dir.lower() == "desc" else "ASC"

    filter_params = dict(filters)
    include_external_items = parse_include_external_items(
        filter_params.pop("include_external_items", None),
        default=True,
    )
    where_clause, bind = _build_filters(filter_params, valid_columns)
    where_clause = append_productive_exclusion(where_clause, include_external_items)
    source = _read_from()

    count_query = text(f"SELECT COUNT(*) AS total FROM {source} {where_clause}")
    total = db.execute(count_query, bind).scalar() or 0

    offset = (page - 1) * page_size
    bind_with_pagination = {**bind, "limit": page_size, "offset": offset}

    data_query = text(
        f"""
        SELECT *
        FROM {source}
        {where_clause}
        ORDER BY {quote_identifier(sort_column)} {direction}
        {_pagination_clause()}
        """
    )
    rows = db.execute(data_query, bind_with_pagination).mappings().all()
    items = _enrich_items(db, [dict(row) for row in rows])

    return {
        "page": page,
        "page_size": page_size,
        "total": total,
        "items": items,
    }


def get_spec_item_by_id(db: Session, item_id: int) -> dict[str, Any] | None:
    query = text(f"SELECT * FROM {_read_from()} WHERE {quote_identifier('id')} = :id")
    row = db.execute(query, {"id": item_id}).mappings().first()
    if not row:
        return None
    enriched = _enrich_items(db, [dict(row)])
    return enriched[0]


def fetch_items_for_export(
    db: Session,
    *,
    columns: list[str] | None = None,
    sort_by: str | None = "id",
    sort_dir: str = "asc",
    **filters: Any,
) -> tuple[list[str], list[dict[str, Any]]]:
    """
    Exporta ocorrências com os mesmos filtros da listagem.
    Colunas virtuais (face, face_label, face_description, item_description)
    são preenchidas no enrich e incluídas no Excel quando solicitadas.
    """
    valid_columns = get_valid_column_names(db)
    enriched_allowed = set(VIRTUAL_ENRICHED_FIELDS)
    all_allowed = set(valid_columns) | enriched_allowed

    if columns:
        # Mantém a ordem pedida pela UI; ignora nomes desconhecidos.
        export_columns = [col for col in columns if col in all_allowed]
    else:
        export_columns = [*valid_columns, *VIRTUAL_ENRICHED_FIELDS]

    if not export_columns:
        export_columns = [*valid_columns, *VIRTUAL_ENRICHED_FIELDS]

    # SELECT só colunas físicas existentes em spec_items.
    physical_columns = [col for col in export_columns if col in valid_columns]
    if "id" not in physical_columns:
        physical_columns = ["id", *physical_columns]
    # Campos usados na descrição técnica — buscamos sempre para montar item_description.
    for required in ("item_type", "nps", "nps_polegadas", "schedule", "geometric_standard",
                     "material_description", "has_nace", "end_conn_1", "end_conn_2", "rating", "mds"):
        if required in valid_columns and required not in physical_columns:
            physical_columns.append(required)

    sort_column = validate_sort_column(
        sort_by if sort_by in valid_columns else "id",
        valid_columns,
    )
    direction = "DESC" if sort_dir.lower() == "desc" else "ASC"
    where_clause, bind = _build_filters(filters, valid_columns)

    select_list = ", ".join(quote_identifier(col) for col in physical_columns)
    data_query = text(
        f"""
        SELECT {select_list}
        FROM {_read_from()}
        {where_clause}
        ORDER BY {quote_identifier(sort_column)} {direction}
        """
    )
    rows = db.execute(data_query, bind).mappings().all()
    enriched = _enrich_items(db, [dict(row) for row in rows])

    for row in enriched:
        for col in export_columns:
            if col in SAP_ENRICHED_FIELDS:
                row[col] = serialize_sap_for_export(row, col)

    return export_columns, enriched


def get_dashboard_stats(db: Session, **filters: Any) -> dict[str, Any]:
    """Estatísticas gerais e Qualidade Cadastral.

    Importante:
    - A fonte de leitura operacional continua sendo spec_items.
    - A Qualidade Cadastral deve medir cobertura do catálogo normalizado,
      usando catalog_items únicos.
    - area_m2_per_m = 0 é valor válido para item não aplicável/não pintável;
      só NULL conta como pendente.
    """
    source = _read_from()
    like_op = like_operator()
    valid_columns = get_valid_column_names(db)
    cfg = get_db_schema_config()

    filter_params = dict(filters)
    include_external_items = parse_include_external_items(
        filter_params.pop("include_external_items", None),
        default=False,
    )
    where_clause, bind = _build_filters(filter_params, valid_columns)
    where_clause = append_productive_exclusion(where_clause, include_external_items)

    # Ocorrências em specs: fica disponível para auditoria/deduplicação.
    total_occurrences = db.execute(
        text(f"SELECT COUNT(*) FROM {source} {where_clause}"),
        bind,
    ).scalar() or 0

    unique_clients = db.execute(
        text(
            f"""
            SELECT COUNT(DISTINCT cliente)
            FROM {source}
            {and_condition(where_clause, "cliente IS NOT NULL AND LTRIM(RTRIM(CAST(cliente AS VARCHAR(1000)))) <> ''")}
            """
        ),
        bind,
    ).scalar() or 0

    unique_specs = db.execute(
        text(
            f"""
            SELECT COUNT(DISTINCT spec_id)
            FROM {source}
            {and_condition(where_clause, "spec_id IS NOT NULL")}
            """
        ),
        bind,
    ).scalar() or 0

    schema = cfg.get("schema") or "public"
    catalog_table = cfg.get("catalog_items_table") or f"{schema}.catalog_items"
    alterdata_table = cfg.get("catalog_item_alterdata_ids_table") or f"{schema}.catalog_item_alterdata_ids"
    spec_catalog_table = cfg.get("spec_catalog_items_table") or f"{schema}.spec_catalog_items"

    item_types_table = f"{schema}.catalog_item_types"
    schedules_table = f"{schema}.catalog_schedules"
    materials_table = f"{schema}.catalog_materials"
    ratings_table = f"{schema}.catalog_ratings"

    def _catalog_blank_sql(expr: str) -> str:
        return f"({expr} IS NULL OR LTRIM(RTRIM(CAST({expr} AS VARCHAR(1000)))) = '')"

    def _catalog_exists_spec(extra_condition: str) -> str:
        return f"""
            EXISTS (
                SELECT 1
                FROM {spec_catalog_table} sci_filter
                JOIN {source} si_filter
                  ON si_filter.id = sci_filter.legacy_spec_item_id
                WHERE sci_filter.catalog_item_id = ci.id
                  AND {extra_condition}
            )
        """

    catalog_conditions: list[str] = []
    catalog_bind: dict[str, Any] = {}

    # Filtros da tela aplicados ao catálogo quando possível.
    global_search = filter_params.get("global_search")
    if global_search:
        occurrence_search = [
            f"CAST(si_filter.cliente AS VARCHAR(1000)) {like_op} :catalog_global_search",
            f"CAST(si_filter.item_key AS VARCHAR(1000)) {like_op} :catalog_global_search",
            f"CAST(si_filter.spec_id AS VARCHAR(1000)) {like_op} :catalog_global_search",
        ]
        if "masterlist_id" in valid_columns:
            occurrence_search.append(
                f"CAST(si_filter.masterlist_id AS VARCHAR(1000)) {like_op} :catalog_global_search"
            )
        catalog_conditions.append(
            "(" + " OR ".join(
                [
                    f"it.item_type {like_op} :catalog_global_search",
                    f"it.short_code {like_op} :catalog_global_search",
                    f"sch.schedule {like_op} :catalog_global_search",
                    f"mat.material_description {like_op} :catalog_global_search",
                    f"CAST(r.rating AS VARCHAR(1000)) {like_op} :catalog_global_search",
                    f"CAST(ci.canonical_item_key AS VARCHAR(1000)) {like_op} :catalog_global_search",
                    _catalog_exists_spec(" OR ".join(occurrence_search)),
                ]
            ) + ")"
        )
        catalog_bind["catalog_global_search"] = f"%{global_search}%"

    if filter_params.get("cliente"):
        catalog_conditions.append(
            _catalog_exists_spec(f"CAST(si_filter.cliente AS VARCHAR(1000)) {like_op} :catalog_cliente")
        )
        catalog_bind["catalog_cliente"] = f"%{filter_params['cliente']}%"

    if filter_params.get("spec_id") not in {None, ""}:
        catalog_conditions.append(_catalog_exists_spec("si_filter.spec_id = :catalog_spec_id"))
        catalog_bind["catalog_spec_id"] = int(filter_params["spec_id"])

    if filter_params.get("masterlist_id") not in {None, ""} and "masterlist_id" in valid_columns:
        catalog_conditions.append(_catalog_exists_spec("si_filter.masterlist_id = :catalog_masterlist_id"))
        catalog_bind["catalog_masterlist_id"] = int(filter_params["masterlist_id"])

    if filter_params.get("item_type"):
        catalog_conditions.append(f"it.item_type {like_op} :catalog_item_type")
        catalog_bind["catalog_item_type"] = f"%{filter_params['item_type']}%"

    if filter_params.get("short_code"):
        catalog_conditions.append(f"it.short_code {like_op} :catalog_short_code")
        catalog_bind["catalog_short_code"] = f"%{filter_params['short_code']}%"

    if filter_params.get("schedule"):
        catalog_conditions.append(f"sch.schedule {like_op} :catalog_schedule")
        catalog_bind["catalog_schedule"] = f"%{filter_params['schedule']}%"

    if filter_params.get("material_description"):
        catalog_conditions.append(f"mat.material_description {like_op} :catalog_material_description")
        catalog_bind["catalog_material_description"] = f"%{filter_params['material_description']}%"

    if filter_params.get("rating"):
        catalog_conditions.append(f"CAST(r.rating AS VARCHAR(1000)) {like_op} :catalog_rating")
        catalog_bind["catalog_rating"] = f"%{filter_params['rating']}%"

    has_nace = filter_params.get("has_nace")
    if has_nace is not None and has_nace != "":
        normalized_has_nace = str(has_nace).lower()
        if normalized_has_nace in {"true", "1", "yes"}:
            catalog_conditions.append(f"mat.has_nace IS {bool_true_sql()}")
        elif normalized_has_nace in {"false", "0", "no"}:
            catalog_conditions.append(f"mat.has_nace IS {bool_false_sql()}")

    def _quality_flag(field: str) -> bool | None:
        value = filter_params.get(field)
        if value is None or value == "":
            return None
        normalized = str(value).lower()
        if normalized not in {"true", "false", "1", "0", "yes", "no"}:
            return None
        return normalized in {"true", "1", "yes"}

    has_weight = _quality_flag("has_weight")
    if has_weight is not None:
        catalog_conditions.append("(ci.weight IS NOT NULL AND ci.weight <> 0)" if has_weight else "(ci.weight IS NULL OR ci.weight = 0)")

    has_paint_area = _quality_flag("has_paint_area")
    if has_paint_area is not None:
        catalog_conditions.append("ci.area_m2_per_m IS NOT NULL" if has_paint_area else "ci.area_m2_per_m IS NULL")

    has_material = _quality_flag("has_material")
    if has_material is not None:
        catalog_conditions.append("ci.material_id IS NOT NULL" if has_material else "ci.material_id IS NULL")

    has_alterdata = _quality_flag("has_alterdata")
    alterdata_exists = f"EXISTS (SELECT 1 FROM {alterdata_table} cai_filter WHERE cai_filter.catalog_item_id = ci.id)"
    sap_exists = catalog_item_has_sap_sql("ci")
    face_family_sql = face_identity_sql("it.item_type")
    # Famílias com face (FF/RF/RTJ) não devem contar ausência de AlterData como incompleto.
    missing_alterdata_sql = f"(NOT ({face_family_sql}) AND NOT {alterdata_exists})"
    if has_alterdata is not None:
        catalog_conditions.append(alterdata_exists if has_alterdata else f"NOT {alterdata_exists}")

    if filter_params.get("sap"):
        catalog_conditions.append(catalog_item_sap_exists_sql("ci", like_op))
        catalog_bind["catalog_filter_sap"] = f"%{filter_params['sap']}%"

    catalog_where_clause = ""
    if catalog_conditions:
        catalog_where_clause = "WHERE " + " AND ".join(catalog_conditions)

    catalog_from = f"""
        FROM {catalog_table} ci
        LEFT JOIN {item_types_table} it ON it.id = ci.item_type_id
        LEFT JOIN {schedules_table} sch ON sch.id = ci.schedule_id
        LEFT JOIN {materials_table} mat ON mat.id = ci.material_id
        LEFT JOIN {ratings_table} r ON r.id = ci.rating_id
        {catalog_where_clause}
    """

    catalog_quality = db.execute(
        text(
            f"""
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN ci.weight IS NOT NULL AND ci.weight <> 0 THEN 1 ELSE 0 END) AS with_weight,
                SUM(CASE WHEN {alterdata_exists} THEN 1 ELSE 0 END) AS with_alterdata,
                SUM(CASE WHEN {missing_alterdata_sql} THEN 1 ELSE 0 END) AS without_alterdata,
                SUM(CASE WHEN ci.area_m2_per_m IS NOT NULL THEN 1 ELSE 0 END) AS with_paint_area,
                SUM(CASE WHEN ci.material_id IS NOT NULL THEN 1 ELSE 0 END) AS with_material,
                SUM(CASE WHEN {sap_exists} THEN 1 ELSE 0 END) AS with_sap_id
            {catalog_from}
            """
        ),
        catalog_bind,
    ).mappings().one()

    total = int(catalog_quality["total"] or 0)
    unique_catalog_items = total
    with_weight = int(catalog_quality["with_weight"] or 0)
    with_alterdata = int(catalog_quality["with_alterdata"] or 0)
    with_paint_area = int(catalog_quality["with_paint_area"] or 0)
    with_material = int(catalog_quality["with_material"] or 0)
    without_alterdata = int(catalog_quality["without_alterdata"] or 0)
    with_sap_id = int(catalog_quality["with_sap_id"] or 0)

    # Por cliente ainda depende das ocorrências em spec, agrupando por item_key.
    # A qualidade geral/família/cards é feita pelo catálogo normalizado.
    item_key_identity_sql = "NULLIF(LTRIM(RTRIM(CAST(item_key AS VARCHAR(1000)))), '')"
    by_client_rows = db.execute(
        text(
            f"""
            SELECT
                COALESCE(cliente, '(sem cliente)') AS cliente,
                COUNT(DISTINCT {item_key_identity_sql}) AS total_occurrences,
                COUNT(DISTINCT spec_id) AS total_specs,
                COUNT(DISTINCT {item_key_identity_sql}) AS total_items_estimate,
                COUNT(DISTINCT CASE WHEN weight IS NULL OR weight = 0 THEN {item_key_identity_sql} END) AS without_weight,
                COUNT(DISTINCT CASE WHEN {_is_blank_sql('alterDataID')} THEN {item_key_identity_sql} END) AS without_alterdata,
                COUNT(DISTINCT CASE WHEN area_m2_per_m IS NULL THEN {item_key_identity_sql} END) AS without_paint_area,
                COUNT(DISTINCT CASE WHEN {_is_blank_sql('material_description')} THEN {item_key_identity_sql} END) AS without_material
            FROM {source}
            {where_clause}
            GROUP BY cliente
            ORDER BY total_occurrences DESC, cliente
            """
        ),
        bind,
    ).mappings().all()

    quality_by_family = db.execute(
        text(
            f"""
            SELECT
                COALESCE(it.item_type, '(sem família)') AS item_type,
                COUNT(*) AS total,
                SUM(CASE WHEN ci.weight IS NULL OR ci.weight = 0 THEN 1 ELSE 0 END) AS without_weight,
                SUM(CASE WHEN {missing_alterdata_sql} THEN 1 ELSE 0 END) AS without_alterdata,
                SUM(CASE WHEN ci.area_m2_per_m IS NULL THEN 1 ELSE 0 END) AS without_paint_area,
                SUM(CASE WHEN ci.material_id IS NULL THEN 1 ELSE 0 END) AS without_material,
                SUM(CASE WHEN NOT ({sap_exists}) THEN 1 ELSE 0 END) AS without_sap_id
            {catalog_from}
            GROUP BY it.item_type
            ORDER BY total DESC, item_type
            """
        ),
        catalog_bind,
    ).mappings().all()

    top_schedules = db.execute(
        text(
            f"""
            SELECT COALESCE(sch.schedule, '(sem schedule)') AS label, COUNT(*) AS total
            {catalog_from}
            GROUP BY sch.schedule
            ORDER BY total DESC
            LIMIT 10
            """
        ),
        catalog_bind,
    ).mappings().all()

    top_materials = db.execute(
        text(
            f"""
            SELECT COALESCE(mat.material_description, '(sem material)') AS label, COUNT(*) AS total
            {catalog_from}
            GROUP BY mat.material_description
            ORDER BY total DESC
            LIMIT 10
            """
        ),
        catalog_bind,
    ).mappings().all()

    total_pipe = db.execute(
        text(
            f"""
            SELECT COUNT(*)
            {catalog_from}
            {and_condition(catalog_where_clause, f"it.item_type {like_op} '%PIPE%'")}
            """
        ),
        catalog_bind,
    ).scalar() or 0

    total_flange = db.execute(
        text(
            f"""
            SELECT COUNT(*)
            {catalog_from}
            {and_condition(catalog_where_clause, f"it.item_type {like_op} '%FLANGE%'")}
            """
        ),
        catalog_bind,
    ).scalar() or 0

    def _pct(row: dict[str, Any], field: str) -> float:
        row_total = int(row.get("total") or row.get("total_occurrences") or 0)
        if row_total <= 0:
            return 0.0
        return round((int(row[field] or 0) / row_total) * 100, 1)

    clients_summary = []
    for row in by_client_rows:
        item = dict(row)
        item["pct_without_weight"] = _pct(item, "without_weight")
        item["pct_without_alterdata"] = _pct(item, "without_alterdata")
        item["pct_without_paint_area"] = _pct(item, "without_paint_area")
        item["pct_without_material"] = _pct(item, "without_material")
        clients_summary.append(item)

    family_quality = []
    for row in quality_by_family:
        item = dict(row)
        item["pct_without_weight"] = _pct(item, "without_weight")
        item["pct_without_alterdata"] = _pct(item, "without_alterdata")
        item["pct_without_paint_area"] = _pct(item, "without_paint_area")
        item["pct_without_material"] = _pct(item, "without_material")
        item["pct_without_sap_id"] = _pct(item, "without_sap_id")
        family_quality.append(item)

    return {
        # Na tela de Qualidade Cadastral, os campos consumidos pelo front
        # precisam usar a mesma base do catálogo. Se total_occurrences ficar
        # com spec_items, o front divide pendências do catálogo por ocorrências
        # de specs e mostra percentuais errados.
        "total_items": int(total),
        "total_occurrences": int(total),
        "unique_clients": int(unique_clients),
        "unique_specs": int(unique_specs),
        "unique_catalog_items": unique_catalog_items,
        "by_client": [{"cliente": r["cliente"], "total": r["total_occurrences"]} for r in clients_summary],
        "clients_summary": clients_summary,
        "quality_by_family": family_quality,
        "top_schedules": [dict(r) for r in top_schedules],
        "top_materials": [dict(r) for r in top_materials],
        "distribution": {
            "with_weight": int(with_weight),
            "without_weight": int(total - with_weight),
            "with_alterdata_id": int(with_alterdata),
            "without_alterdata_id": int(without_alterdata),
            "with_paint_area": int(with_paint_area),
            "without_paint_area": int(total - with_paint_area),
            "with_material": int(with_material),
            "without_material": int(total - with_material),
            "with_sap_id": int(with_sap_id),
            "without_sap_id": int(total - with_sap_id),
        },
        "total_pipe": int(total_pipe),
        "total_flange": int(total_flange),
        "with_alterdata_id": int(with_alterdata),
        "without_alterdata_id": int(without_alterdata),
        "productive_scope": {
            "include_external_items": include_external_items,
            "note": PRODUCTIVE_DASHBOARD_NOTE,
            "excluded_markers": list(EXCLUDED_ITEM_TYPE_MARKERS),
        },
    }

def _pct_from_counts(row: dict[str, Any], numer_field: str, denom_field: str = "total_occurrences") -> float:
    row_total = int(row.get(denom_field) or row.get("total") or row.get("total_occurrences") or 0)
    if row_total <= 0:
        return 0.0
    return round((int(row[numer_field] or 0) / row_total) * 100, 1)


def _quality_item_identity_sql(valid_columns: set[str]) -> str:
    item_key_expr = "NULLIF(LTRIM(RTRIM(CAST(item_key AS VARCHAR(1000)))), '')"

    if "catalog_item_id" in valid_columns:
        return f"COALESCE(CAST(catalog_item_id AS VARCHAR(1000)), {item_key_expr})"

    return item_key_expr


def _quality_agg_sql(item_identity_sql: str) -> str:
    return f"""
        COUNT(DISTINCT {item_identity_sql}) AS total_occurrences,
        COUNT(DISTINCT {item_identity_sql}) AS total_items_estimate,
        COUNT(DISTINCT CASE WHEN weight IS NULL OR weight = 0 THEN {item_identity_sql} END) AS without_weight,
        COUNT(DISTINCT CASE WHEN {_is_blank_sql('alterDataID')} THEN {item_identity_sql} END) AS without_alterdata,
        COUNT(DISTINCT CASE WHEN area_m2_per_m IS NULL THEN {item_identity_sql} END) AS without_paint_area,
        COUNT(DISTINCT CASE WHEN {_is_blank_sql('material_description')} THEN {item_identity_sql} END) AS without_material
    """


def _enrich_quality_percentages(item: dict[str, Any], denom_field: str = "total_occurrences") -> dict[str, Any]:
    item["pct_without_weight"] = _pct_from_counts(item, "without_weight", denom_field)
    item["pct_without_alterdata"] = _pct_from_counts(item, "without_alterdata", denom_field)
    item["pct_without_paint_area"] = _pct_from_counts(item, "without_paint_area", denom_field)
    item["pct_without_material"] = _pct_from_counts(item, "without_material", denom_field)
    return item


def _enrich_specs_with_code(db: Session, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Anexa spec_code (ex.: 01C21) a partir da tabela specs."""
    if not rows:
        return rows

    for row in rows:
        row.setdefault("spec_code", None)

    ids = sorted({int(row["spec_id"]) for row in rows if row.get("spec_id") is not None})
    if not ids:
        return rows

    result = db.execute(
        text("SELECT id, spec_code, revision FROM specs WHERE id IN :ids").bindparams(
            bindparam("ids", expanding=True)
        ),
        {"ids": ids},
    ).mappings().all()
    by_id = {int(row["id"]): dict(row) for row in result}

    for row in rows:
        meta = by_id.get(int(row["spec_id"])) if row.get("spec_id") is not None else None
        if not meta:
            continue
        row["spec_code"] = meta.get("spec_code")
        # Preferir revisão canônica de specs quando disponíveis.
        if meta.get("revision") and not row.get("revision"):
            row["revision"] = meta.get("revision")

    return rows


def _lookup_spec_code(db: Session, spec_id: int) -> tuple[str | None, str | None]:
    row = db.execute(
        text("SELECT spec_code, revision FROM specs WHERE id = :id"),
        {"id": spec_id},
    ).mappings().first()
    if not row:
        return None, None
    return row.get("spec_code"), row.get("revision")


def _prepare_dashboard_scope(db: Session, **filters: Any) -> tuple[str, str, dict[str, Any], bool]:
    source = _read_from()
    valid_columns = get_valid_column_names(db)
    filter_params = dict(filters)
    include_external_items = parse_include_external_items(
        filter_params.pop("include_external_items", None),
        default=False,
    )
    where_clause, bind = _build_filters(filter_params, valid_columns)
    where_clause = append_productive_exclusion(where_clause, include_external_items)
    return source, where_clause, bind, include_external_items


def _productive_scope_payload(include_external_items: bool) -> dict[str, Any]:
    return {
        "include_external_items": include_external_items,
        "note": PRODUCTIVE_DASHBOARD_NOTE,
        "excluded_markers": list(EXCLUDED_ITEM_TYPE_MARKERS),
    }


def list_clients_page(db: Session, **filters: Any) -> dict[str, Any]:
    source, where_clause, bind, include_external_items = _prepare_dashboard_scope(db, **filters)
    valid_columns = set(get_valid_column_names(db))
    item_identity_sql = _quality_item_identity_sql(valid_columns)
    quality_agg = _quality_agg_sql(item_identity_sql)

    rows = db.execute(
        text(
            f"""
            SELECT
                COALESCE(cliente, '(sem cliente)') AS cliente,
                COUNT(DISTINCT spec_id) AS total_specs,
                {quality_agg}
            FROM {source}
            {where_clause}
            GROUP BY cliente
            ORDER BY total_occurrences DESC, cliente
            """
        ),
        bind,
    ).mappings().all()

    items = [_enrich_quality_percentages(dict(row)) for row in rows]

    return {
        "items": items,
        "total": len(items),
        "productive_scope": _productive_scope_payload(include_external_items),
    }


def list_specs_summary(db: Session, **filters: Any) -> dict[str, Any]:
    source, where_clause, bind, include_external_items = _prepare_dashboard_scope(db, **filters)
    valid_columns = set(get_valid_column_names(db))
    item_identity_sql = _quality_item_identity_sql(valid_columns)
    quality_agg = _quality_agg_sql(item_identity_sql)

    rows = db.execute(
        text(
            f"""
            SELECT
                spec_id,
                MAX(cliente) AS cliente,
                MAX(eds_vds) AS revision,
                {quality_agg}
            FROM {source}
            {and_condition(where_clause, "spec_id IS NOT NULL")}
            GROUP BY spec_id
            ORDER BY total_occurrences DESC, spec_id
            """
        ),
        bind,
    ).mappings().all()

    items = _enrich_specs_with_code(
        db,
        [_enrich_quality_percentages(dict(row)) for row in rows],
    )

    return {
        "items": items,
        "total": len(items),
        "productive_scope": _productive_scope_payload(include_external_items),
    }


def get_client_detail(db: Session, cliente: str, **filters: Any) -> dict[str, Any]:
    merged = {**filters, "cliente": cliente}
    stats = get_dashboard_stats(db, **merged)

    source, where_clause, bind, include_external_items = _prepare_dashboard_scope(db, **merged)
    valid_columns = set(get_valid_column_names(db))
    item_identity_sql = _quality_item_identity_sql(valid_columns)
    quality_agg = _quality_agg_sql(item_identity_sql)

    spec_rows = db.execute(
        text(
            f"""
            SELECT
                spec_id,
                MAX(eds_vds) AS revision,
                {quality_agg}
            FROM {source}
            {and_condition(where_clause, "spec_id IS NOT NULL")}
            GROUP BY spec_id
            ORDER BY total_occurrences DESC, spec_id
            """
        ),
        bind,
    ).mappings().all()

    specs = _enrich_specs_with_code(
        db,
        [_enrich_quality_percentages(dict(row)) for row in spec_rows],
    )

    summary_total = sum(int(row.get("total_occurrences") or 0) for row in specs)
    summary_without_weight = sum(int(row.get("without_weight") or 0) for row in specs)
    summary_without_alterdata = sum(int(row.get("without_alterdata") or 0) for row in specs)
    summary_without_paint_area = sum(int(row.get("without_paint_area") or 0) for row in specs)
    summary_without_material = sum(int(row.get("without_material") or 0) for row in specs)

    summary_row = {
        "cliente": cliente,
        "total_occurrences": summary_total,
        "total_specs": len(specs),
        "total_items_estimate": summary_total,
        "without_weight": summary_without_weight,
        "without_alterdata": summary_without_alterdata,
        "without_paint_area": summary_without_paint_area,
        "without_material": summary_without_material,
    }
    summary_row = _enrich_quality_percentages(summary_row)

    return {
        "cliente": cliente,
        "summary": summary_row,
        "total_occurrences": summary_total,
        "total_specs": len(specs),
        "unique_catalog_items": summary_total,
        "distribution": stats["distribution"],
        "quality_by_family": stats["quality_by_family"],
        "specs": specs,
        "productive_scope": _productive_scope_payload(include_external_items),
    }


def get_spec_detail(db: Session, spec_id: int, **filters: Any) -> dict[str, Any]:
    merged = {**filters, "spec_id": spec_id}
    stats = get_dashboard_stats(db, **merged)
    source, where_clause, bind, _ = _prepare_dashboard_scope(db, **merged)
    meta = db.execute(
        text(
            f"""
            SELECT MAX(cliente) AS cliente, MAX(eds_vds) AS revision
            FROM {source}
            {where_clause}
            """
        ),
        bind,
    ).mappings().first()
    spec_code, specs_revision = _lookup_spec_code(db, spec_id)
    revision = (meta["revision"] if meta else None) or specs_revision

    return {
        "spec_id": spec_id,
        "spec_code": spec_code,
        "cliente": meta["cliente"] if meta else None,
        "revision": revision,
        "total_occurrences": stats["total_occurrences"],
        "unique_catalog_items": stats["unique_catalog_items"],
        "distribution": stats["distribution"],
        "quality_by_family": stats["quality_by_family"],
        "productive_scope": stats["productive_scope"],
        "summary": _enrich_quality_percentages(
            {
                "total_occurrences": stats["total_occurrences"],
                "without_weight": stats["distribution"]["without_weight"],
                "without_alterdata": stats["distribution"]["without_alterdata_id"],
                "without_paint_area": stats["distribution"]["without_paint_area"],
                "without_material": stats["distribution"]["without_material"],
            }
        ),
    }


def _count_unique_catalog_items(
    db: Session,
    source: str,
    where_clause: str,
    bind: dict[str, Any],
) -> int | None:
    cfg = get_db_schema_config()
    if cfg.get("use_catalog_writes"):
        try:
            count = db.execute(
                text(f"SELECT COUNT(*) FROM {cfg['catalog_items_table']}"),
            ).scalar()
            return int(count or 0)
        except Exception:
            pass

    count = db.execute(
        text(
            f"""
            SELECT COUNT(DISTINCT NULLIF(LTRIM(RTRIM(CAST(item_key AS VARCHAR(1000)))), ''))
            FROM {source}
            {where_clause}
            """
        ),
        bind,
    ).scalar()
    return int(count or 0)


def get_existing_ids(db: Session, ids: list[int]) -> set[int]:
    if not ids:
        return set()
    query = text(
        f"""
        SELECT {quote_identifier('id')}
        FROM {_read_from()}
        WHERE {quote_identifier('id')} IN :ids
        """
    ).bindparams(bindparam("ids", expanding=True))
    rows = db.execute(query, {"ids": ids}).scalars().all()
    return set(rows)


def get_next_id(db: Session) -> int:
    cfg = get_db_schema_config()
    if _use_catalog_writes():
        table = cfg["spec_catalog_items_table"]
        query = text(
            f"""
            SELECT COALESCE(MAX({quote_identifier('id')}), 0) + 1
            FROM {table}
            """
        )
    else:
        query = text(
            f"""
            SELECT COALESCE(MAX({quote_identifier('id')}), 0) + 1
            FROM {_read_from()}
            """
        )
    result = db.execute(query).scalar()
    return int(result)


def upsert_spec_item(db: Session, item_id: int, data: dict[str, Any], is_update: bool) -> dict[str, Any] | None:
    if _use_catalog_writes():
        payload = {**data, "id": item_id}
        result = upsert_spec_item_from_flat_payload(
            db,
            payload,
            legacy_spec_item_id=item_id,
            is_update=is_update,
        )
        return result

    if is_update:
        set_parts = []
        bind: dict[str, Any] = {"id": item_id}
        for key, value in data.items():
            if key == "id":
                continue
            set_parts.append(f"{quote_identifier(key)} = :{key}")
            bind[key] = value
        if not set_parts:
            return None
        query = text(
            f"UPDATE {_read_from()} SET {', '.join(set_parts)} WHERE {quote_identifier('id')} = :id"
        )
        db.execute(query, bind)
    else:
        columns = ["id"] + list(data.keys())
        values = [":id"] + [f":{col}" for col in data.keys()]
        bind = {"id": item_id, **data}
        col_list = ", ".join(quote_identifier(col) for col in columns)
        val_list = ", ".join(values)
        query = text(f"INSERT INTO {_read_from()} ({col_list}) VALUES ({val_list})")
        db.execute(query, bind)
    return None


def delete_spec_item(db: Session, item_id: int) -> None:
    if _use_catalog_writes():
        deactivate_spec_occurrence(db, item_id)
        return
    raise CatalogUpsertError("DELETE direto não suportado no modo legado.")


CATALOG_QUALITY_SORT_COLUMNS = {
    "catalog_item_id": "ci.id",
    "item_type": "it.item_type",
    "short_code": "it.short_code",
    "schedule": "sch.schedule",
    "material_description": "mat.material_description",
    "rating": "r.rating",
}

CATALOG_QUALITY_EXPORT_COLUMNS = [
    "catalog_item_id",
    "item_type",
    "short_code",
    "schedule",
    "material_description",
    "rating",
    "sap_label",
    "sap_codes_label",
    "sap_descriptions_label",
    "sap_match_methods_label",
    "sap_confidences_label",
    "sap_match_count",
    "sap_best_confidence",
]


def _build_catalog_quality_scope(
    db: Session,
    filter_params: dict[str, Any],
    *,
    include_external_items: bool,
) -> dict[str, Any]:
    """Monta FROM/WHERE do catálogo normalizado com os mesmos filtros da qualidade cadastral."""
    source = _read_from()
    like_op = like_operator()
    valid_columns = get_valid_column_names(db)
    where_clause, bind = _build_filters(filter_params, valid_columns)
    where_clause = append_productive_exclusion(where_clause, include_external_items)

    cfg = get_db_schema_config()
    schema = cfg.get("schema") or "public"
    catalog_table = cfg.get("catalog_items_table") or f"{schema}.catalog_items"
    alterdata_table = cfg.get("catalog_item_alterdata_ids_table") or f"{schema}.catalog_item_alterdata_ids"
    spec_catalog_table = cfg.get("spec_catalog_items_table") or f"{schema}.spec_catalog_items"
    item_types_table = f"{schema}.catalog_item_types"
    schedules_table = f"{schema}.catalog_schedules"
    materials_table = f"{schema}.catalog_materials"
    ratings_table = f"{schema}.catalog_ratings"

    def _catalog_exists_spec(extra_condition: str) -> str:
        return f"""
            EXISTS (
                SELECT 1
                FROM {spec_catalog_table} sci_filter
                JOIN {source} si_filter
                  ON si_filter.id = sci_filter.legacy_spec_item_id
                WHERE sci_filter.catalog_item_id = ci.id
                  AND {extra_condition}
            )
        """

    catalog_conditions: list[str] = []
    catalog_bind: dict[str, Any] = {}

    global_search = filter_params.get("global_search")
    if global_search:
        occurrence_search = [
            f"CAST(si_filter.cliente AS VARCHAR(1000)) {like_op} :catalog_global_search",
            f"CAST(si_filter.item_key AS VARCHAR(1000)) {like_op} :catalog_global_search",
            f"CAST(si_filter.spec_id AS VARCHAR(1000)) {like_op} :catalog_global_search",
        ]
        if "masterlist_id" in valid_columns:
            occurrence_search.append(
                f"CAST(si_filter.masterlist_id AS VARCHAR(1000)) {like_op} :catalog_global_search"
            )
        catalog_conditions.append(
            "(" + " OR ".join(
                [
                    f"it.item_type {like_op} :catalog_global_search",
                    f"it.short_code {like_op} :catalog_global_search",
                    f"sch.schedule {like_op} :catalog_global_search",
                    f"mat.material_description {like_op} :catalog_global_search",
                    f"CAST(r.rating AS VARCHAR(1000)) {like_op} :catalog_global_search",
                    f"CAST(ci.canonical_item_key AS VARCHAR(1000)) {like_op} :catalog_global_search",
                    _catalog_exists_spec(" OR ".join(occurrence_search)),
                    catalog_item_sap_exists_sql("ci", like_op, "catalog_global_search"),
                ]
            ) + ")"
        )
        catalog_bind["catalog_global_search"] = f"%{global_search}%"

    if filter_params.get("cliente"):
        catalog_conditions.append(
            _catalog_exists_spec(f"CAST(si_filter.cliente AS VARCHAR(1000)) {like_op} :catalog_cliente")
        )
        catalog_bind["catalog_cliente"] = f"%{filter_params['cliente']}%"

    if filter_params.get("spec_id") not in {None, ""}:
        catalog_conditions.append(_catalog_exists_spec("si_filter.spec_id = :catalog_spec_id"))
        catalog_bind["catalog_spec_id"] = int(filter_params["spec_id"])

    if filter_params.get("masterlist_id") not in {None, ""} and "masterlist_id" in valid_columns:
        catalog_conditions.append(_catalog_exists_spec("si_filter.masterlist_id = :catalog_masterlist_id"))
        catalog_bind["catalog_masterlist_id"] = int(filter_params["masterlist_id"])

    for field, bind_key in (
        ("item_type", "catalog_item_type"),
        ("short_code", "catalog_short_code"),
        ("schedule", "catalog_schedule"),
        ("material_description", "catalog_material_description"),
    ):
        if filter_params.get(field):
            table_col = {
                "item_type": "it.item_type",
                "short_code": "it.short_code",
                "schedule": "sch.schedule",
                "material_description": "mat.material_description",
            }[field]
            catalog_conditions.append(f"{table_col} {like_op} :{bind_key}")
            catalog_bind[bind_key] = f"%{filter_params[field]}%"

    if filter_params.get("rating"):
        catalog_conditions.append(f"CAST(r.rating AS VARCHAR(1000)) {like_op} :catalog_rating")
        catalog_bind["catalog_rating"] = f"%{filter_params['rating']}%"

    has_nace = filter_params.get("has_nace")
    if has_nace is not None and has_nace != "":
        normalized_has_nace = str(has_nace).lower()
        if normalized_has_nace in {"true", "1", "yes"}:
            catalog_conditions.append(f"mat.has_nace IS {bool_true_sql()}")
        elif normalized_has_nace in {"false", "0", "no"}:
            catalog_conditions.append(f"mat.has_nace IS {bool_false_sql()}")

    def _quality_flag(field: str) -> bool | None:
        value = filter_params.get(field)
        if value is None or value == "":
            return None
        normalized = str(value).lower()
        if normalized not in {"true", "false", "1", "0", "yes", "no"}:
            return None
        return normalized in {"true", "1", "yes"}

    has_weight = _quality_flag("has_weight")
    if has_weight is not None:
        catalog_conditions.append("(ci.weight IS NOT NULL AND ci.weight <> 0)" if has_weight else "(ci.weight IS NULL OR ci.weight = 0)")

    has_paint_area = _quality_flag("has_paint_area")
    if has_paint_area is not None:
        catalog_conditions.append("ci.area_m2_per_m IS NOT NULL" if has_paint_area else "ci.area_m2_per_m IS NULL")

    has_material = _quality_flag("has_material")
    if has_material is not None:
        catalog_conditions.append("ci.material_id IS NOT NULL" if has_material else "ci.material_id IS NULL")

    alterdata_exists = f"EXISTS (SELECT 1 FROM {alterdata_table} cai_filter WHERE cai_filter.catalog_item_id = ci.id)"
    has_alterdata = _quality_flag("has_alterdata")
    if has_alterdata is not None:
        catalog_conditions.append(alterdata_exists if has_alterdata else f"NOT {alterdata_exists}")

    if filter_params.get("sap"):
        catalog_conditions.append(catalog_item_sap_exists_sql("ci", like_op))
        catalog_bind["catalog_filter_sap"] = f"%{filter_params['sap']}%"

    catalog_where_clause = ""
    if catalog_conditions:
        catalog_where_clause = "WHERE " + " AND ".join(catalog_conditions)

    catalog_from = f"""
        FROM {catalog_table} ci
        LEFT JOIN {item_types_table} it ON it.id = ci.item_type_id
        LEFT JOIN {schedules_table} sch ON sch.id = ci.schedule_id
        LEFT JOIN {materials_table} mat ON mat.id = ci.material_id
        LEFT JOIN {ratings_table} r ON r.id = ci.rating_id
        {catalog_where_clause}
    """

    return {
        "catalog_from": catalog_from,
        "catalog_bind": catalog_bind,
        "source": source,
        "where_clause": where_clause,
        "bind": bind,
    }


def list_catalog_quality_items(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 50,
    sort_by: str | None = "catalog_item_id",
    sort_dir: str = "asc",
    **filters: Any,
) -> dict[str, Any]:
    filter_params = dict(filters)
    include_external_items = parse_include_external_items(
        filter_params.pop("include_external_items", None),
        default=False,
    )
    scope = _build_catalog_quality_scope(
        db,
        filter_params,
        include_external_items=include_external_items,
    )
    catalog_from = scope["catalog_from"]
    catalog_bind = scope["catalog_bind"]

    total = db.execute(
        text(f"SELECT COUNT(*) {catalog_from}"),
        catalog_bind,
    ).scalar() or 0

    sort_column = CATALOG_QUALITY_SORT_COLUMNS.get(sort_by or "catalog_item_id", "ci.id")
    direction = "DESC" if str(sort_dir).lower() == "desc" else "ASC"
    offset = (page - 1) * page_size
    bind_with_pagination = {**catalog_bind, "limit": page_size, "offset": offset}

    rows = db.execute(
        text(
            f"""
            SELECT
                ci.id AS catalog_item_id,
                it.item_type,
                it.short_code,
                sch.schedule,
                mat.material_description,
                r.rating
            {catalog_from}
            ORDER BY {sort_column} {direction}
            {_pagination_clause()}
            """
        ),
        bind_with_pagination,
    ).mappings().all()

    items = enrich_catalog_items_with_sap(db, [dict(row) for row in rows])
    return {
        "page": page,
        "page_size": page_size,
        "total": int(total),
        "items": items,
    }


def fetch_catalog_quality_for_export(
    db: Session,
    *,
    columns: list[str] | None = None,
    sort_by: str | None = "catalog_item_id",
    sort_dir: str = "asc",
    **filters: Any,
) -> tuple[list[str], list[dict[str, Any]]]:
    export_columns = columns or CATALOG_QUALITY_EXPORT_COLUMNS
    filter_params = dict(filters)
    include_external_items = parse_include_external_items(
        filter_params.pop("include_external_items", None),
        default=False,
    )
    scope = _build_catalog_quality_scope(
        db,
        filter_params,
        include_external_items=include_external_items,
    )
    catalog_from = scope["catalog_from"]
    catalog_bind = scope["catalog_bind"]
    sort_column = CATALOG_QUALITY_SORT_COLUMNS.get(sort_by or "catalog_item_id", "ci.id")
    direction = "DESC" if str(sort_dir).lower() == "desc" else "ASC"

    rows = db.execute(
        text(
            f"""
            SELECT
                ci.id AS catalog_item_id,
                it.item_type,
                it.short_code,
                sch.schedule,
                mat.material_description,
                r.rating
            {catalog_from}
            ORDER BY {sort_column} {direction}
            """
        ),
        catalog_bind,
    ).mappings().all()

    enriched = enrich_catalog_items_with_sap(db, [dict(row) for row in rows])
    for row in enriched:
        for col in export_columns:
            if col in SAP_ENRICHED_FIELDS:
                row[col] = serialize_sap_for_export(row, col)

    return export_columns, enriched

