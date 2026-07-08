"""Testes de identidade canônica do catálogo normalizado."""

from decimal import Decimal

from app.services.catalog_identity import (
    alterdata_optional_for_item_type,
    build_canonical_item_key,
    include_face_in_identity,
    include_radius_in_identity,
)

failed = 0


def check(name: str, condition: bool) -> None:
    global failed
    if condition:
        print(f"OK   {name}")
    else:
        print(f"FAIL {name}")
        failed += 1


check("radius only for curves ELL", include_radius_in_identity("LR ELL 90 DEG"))
check("radius for ELBOW", include_radius_in_identity("LR ELBOW 90 DEG"))
check("radius not for pipe", not include_radius_in_identity("PIPE"))

check("face for flange", include_face_in_identity("WN FLANGE"))
check("face for paddle blank", include_face_in_identity("PADDLE BLANK"))
check("face for spectacle blank", include_face_in_identity("SPECTACLE BLANK"))
check("face for bleed ring", include_face_in_identity("BLEED RING"))
check("face not for pipe", not include_face_in_identity("PIPE"))
check("alterdata optional for flange", alterdata_optional_for_item_type("BLIND FLANGE"))
check("alterdata required for pipe", not alterdata_optional_for_item_type("PIPE"))

key_sch40 = build_canonical_item_key(
    {
        "item_type": "LR ELBOW 90 DEG",
        "short_code": "ELL",
        "nps": Decimal("4"),
        "schedule": "SCH40",
        "geometric_standard": "ASME",
        "material_description": "CARBON STEEL",
        "has_nace": False,
        "end_conn_1": "BW",
        "end_conn_2": "BW",
        "mds": "CS",
        "rating": "150",
        "pipe_seam_type": None,
        "radius": Decimal("1.5"),
    }
)
key_sch80 = build_canonical_item_key(
    {
        "item_type": "LR ELBOW 90 DEG",
        "short_code": "ELL",
        "nps": Decimal("4"),
        "schedule": "SCH80",
        "geometric_standard": "ASME",
        "material_description": "CARBON STEEL",
        "has_nace": False,
        "end_conn_1": "BW",
        "end_conn_2": "BW",
        "mds": "CS",
        "rating": "150",
        "pipe_seam_type": None,
        "radius": Decimal("1.5"),
    }
)
check("schedule change produces different canonical key", key_sch40 != key_sch80)
check("schedule present in key", "schedule=SCH80" in key_sch80)

pipe_key = build_canonical_item_key(
    {
        "item_type": "PIPE",
        "short_code": "PIP",
        "nps": Decimal("2"),
        "schedule": "SCH40",
        "radius": Decimal("99"),
        "face": "RF",
    }
)
check("pipe ignores radius in key", "radius=" not in pipe_key)
check("pipe ignores face in key", "face=" not in pipe_key)

ff_key = build_canonical_item_key(
    {
        "item_type": "BLIND FLANGE",
        "short_code": "BLF",
        "nps": Decimal("4"),
        "rating": "150",
        "face": "FF",
    }
)
rf_key = build_canonical_item_key(
    {
        "item_type": "BLIND FLANGE",
        "short_code": "BLF",
        "nps": Decimal("4"),
        "rating": "150",
        "face": "RF",
    }
)
check("face change produces different key", ff_key != rf_key)
check("face present in flange key", "face=FF" in ff_key)

if failed:
    raise SystemExit(1)

print("All catalog identity tests passed.")
