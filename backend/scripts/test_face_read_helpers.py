"""Testes leves de face label / descrição técnica (somente leitura)."""

from app.services.catalog_identity import (
    build_item_technical_description,
    format_face_label,
)

failed = 0


def check(name: str, condition: bool) -> None:
    global failed
    if condition:
        print(f"OK   {name}")
    else:
        print(f"FAIL {name}")
        failed += 1


check("format face label", format_face_label("RF", "Face com ressalto") == "RF - Face com ressalto")
check("no face label when empty", format_face_label(None, "x") is None)
check("no null string", format_face_label("NULL", "x") is None)

desc = build_item_technical_description(
    {
        "item_type": "BLIND FLANGE",
        "nps_polegadas": '4"',
        "schedule": None,
        "material_description": "A105",
        "has_nace": True,
        "face": "RF",
        "end_conn_1": "RF",
        "rating": "150",
    }
)
check("desc includes face code", desc is not None and "RF" in desc)
check("desc includes type", desc is not None and "BLIND FLANGE" in desc)

no_face = build_item_technical_description(
    {
        "item_type": "PIPE",
        "nps": "2",
        "schedule": "40",
        "face": None,
    }
)
check("pipe has no NULL face", no_face is not None and "NULL" not in no_face)
check("pipe description without RF/FF/RTJ forced", no_face is not None and " FF" not in f" {no_face} " and " RF" not in f" {no_face} ")

if failed:
    raise SystemExit(1)

print("All face read helpers passed.")
