import re
import unicodedata
from datetime import datetime, timezone
from random import choices
from string import ascii_uppercase, digits


def normalize_text(value: str) -> str:
    value = value or ""
    normalized = unicodedata.normalize("NFD", value)
    without_marks = "".join(ch for ch in normalized if unicodedata.category(ch) != "Mn")
    without_marks = without_marks.replace("ñ", "n").replace("Ñ", "N")
    clean = re.sub(r"\s+", " ", without_marks).strip().lower()
    return clean


def format_clp(price: float | int | str) -> str:
    try:
        value = int(float(str(price).replace(".", "").replace(",", ".")))
    except (TypeError, ValueError):
        value = 0
    chunks = f"{value:,}".replace(",", ".")
    return f"${chunks}"


def safe_int(value: str | int | float | None, default: int = 0) -> int:
    try:
        if value is None or value == "":
            return default
        return int(float(str(value).strip()))
    except (ValueError, TypeError):
        return default


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def generate_order_code() -> str:
    return "OC-" + "".join(choices(ascii_uppercase + digits, k=8))
