from __future__ import annotations

import re
from typing import Dict, Optional

from app.utils import normalize_text


SYNONYMS: dict[str, list[str]] = {
    "velador": ["veladores", "mesa de noche", "mesa noche", "nochero", "buro", "buró"],
    "comoda": ["cómoda", "chifonier", "cajonera"],
    "rack": ["mueble tv", "mueble para tv", "tv"],
    "arrimo": ["consola", "mesa arrimo"],
    "espejo": ["espejos"],
    "comedor": ["mesa comedor", "comedor completo"],
}

DELIVERY_KEYWORDS = {
    "despacho": "Despacho",
    "retiro": "Retiro",
}

PAYMENT_KEYWORDS = {
    "transferencia": "Transferencia",
    "webpay": "Webpay",
    "efectivo": "Efectivo",
}


def expand_query(text: str) -> list[str]:
    normalized = normalize_text(text)
    if not normalized:
        return []
    expanded = {normalized}
    for canonical, words in SYNONYMS.items():
        all_words = {canonical, *words}
        normalized_words = {normalize_text(w) for w in all_words}
        if normalized in normalized_words:
            expanded.update(normalized_words)
            expanded.add(canonical)
        elif any(word in normalized for word in normalized_words):
            expanded.add(canonical)
            expanded.update(normalized_words)
    return list(expanded)


def classify_intent(text: str) -> str:
    normalized = normalize_text(text)
    if normalized in {"hola", "buenas", "buenos dias", "buenas tardes", "buenas noches"}:
        return "greeting"
    if "humano" in normalized or "asesor" in normalized or "vendedor" in normalized:
        return "human"
    if "catalog" in normalized:
        return "catalog"
    if normalized in {"menu", "inicio", "start", "/start"}:
        return "menu"
    if "reclamo" in normalized or "queja" in normalized:
        return "claim"
    if any(k in normalized for k in PAYMENT_KEYWORDS) or any(k in normalized for k in DELIVERY_KEYWORDS):
        return "checkout_data"
    return "search"


def parse_selection(text: str, max_result: int) -> Optional[int]:
    normalized = normalize_text(text)
    if normalized.isdigit():
        value = int(normalized)
        if 1 <= value <= max_result:
            return value
    return None


def parse_checkout_data(text: str) -> Dict[str, str]:
    normalized = normalize_text(text)
    parts = re.split(r"[,;/]|\s{2,}|\n", normalized)
    tokens = [token.strip() for token in parts if token.strip()]
    words = normalize_text(" ".join(tokens)).split()

    result: Dict[str, str] = {}

    for token in tokens + words:
        if token in DELIVERY_KEYWORDS:
            result["delivery"] = DELIVERY_KEYWORDS[token]
        if token in PAYMENT_KEYWORDS:
            result["payment"] = PAYMENT_KEYWORDS[token]

    if result.get("delivery") == "Despacho":
        commune = _extract_commune(words)
        if commune:
            result["commune"] = commune.title()
    elif result.get("delivery") == "Retiro":
        result["commune"] = "No aplica"

    return result


def _extract_commune(words: list[str]) -> str:
    blocked = set(DELIVERY_KEYWORDS) | set(PAYMENT_KEYWORDS) | {
        "confirmar",
        "editar",
        "comprar",
        "cancel",
        "cancelar",
    }
    commune_tokens = [w for w in words if w not in blocked]
    if commune_tokens:
        return " ".join(commune_tokens)
    return ""
