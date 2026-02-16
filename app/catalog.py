from __future__ import annotations

from dataclasses import dataclass
from threading import RLock
from time import time
from typing import Any

from rapidfuzz import fuzz

from app.nlp import expand_query
from app.utils import format_clp, normalize_text, safe_int


REQUIRED_COLUMNS = [
    "sku",
    "producto_id",
    "producto_norm",
    "Macro-Categoría por Ambiente",
    "categoria",
    "color",
    "precio",
    "stock",
    "despacho",
    "retiro",
    "link_producto",
    "link_imagen",
    "activo",
]


@dataclass
class Product:
    sku: str
    producto_id: str
    producto_norm: str
    macro_categoria: str
    categoria: str
    color: str
    precio: int
    stock: int
    despacho: str
    retiro: str
    link_producto: str
    link_imagen: str
    activo: str

    @property
    def precio_clp(self) -> str:
        return format_clp(self.precio)


class CatalogService:
    def __init__(self, sheets_client, sheet_tab: str, refresh_seconds: int, max_results: int) -> None:
        self.sheets_client = sheets_client
        self.sheet_tab = sheet_tab
        self.refresh_seconds = refresh_seconds
        self.max_results = max_results
        self._last_refresh = 0.0
        self._products: list[Product] = []
        self._lock = RLock()

    def ensure_fresh(self) -> None:
        with self._lock:
            now = time()
            if now - self._last_refresh < self.refresh_seconds and self._products:
                return
            rows = self.sheets_client.read_range(f"{self.sheet_tab}!A:Z")
            self._products = self._parse_rows(rows)
            self._last_refresh = now

    def list_products(self) -> list[Product]:
        self.ensure_fresh()
        return list(self._products)

    def search(self, query: str) -> list[Product]:
        self.ensure_fresh()
        expanded = expand_query(query)
        if not expanded:
            return []

        scored: list[tuple[int, Product]] = []
        for product in self._products:
            haystack = " ".join(
                [
                    normalize_text(product.producto_norm),
                    normalize_text(product.macro_categoria),
                    normalize_text(product.categoria),
                    normalize_text(product.color),
                ]
            )
            best = max(fuzz.token_set_ratio(term, haystack) for term in expanded)
            if any(term in haystack for term in expanded):
                best = max(best, 90)
            if best >= 55:
                scored.append((best, product))

        scored.sort(key=lambda item: (item[0], item[1].stock, -item[1].precio), reverse=True)
        return [product for _, product in scored[: self.max_results]]

    def get_by_id(self, producto_id: str) -> Product | None:
        self.ensure_fresh()
        for product in self._products:
            if product.producto_id == producto_id:
                return product
        return None

    @staticmethod
    def _parse_rows(rows: list[list[Any]]) -> list[Product]:
        if not rows:
            return []

        header = rows[0]
        positions = {name: idx for idx, name in enumerate(header)}

        def value(row: list[Any], col: str) -> str:
            idx = positions.get(col)
            if idx is None or idx >= len(row):
                return ""
            return str(row[idx]).strip()

        parsed: list[Product] = []
        for row in rows[1:]:
            if not row:
                continue
            active_raw = normalize_text(value(row, "activo"))
            if active_raw in {"0", "no", "false", "inactivo"}:
                continue

            product = Product(
                sku=value(row, "sku"),
                producto_id=value(row, "producto_id") or value(row, "sku"),
                producto_norm=value(row, "producto_norm"),
                macro_categoria=value(row, "Macro-Categoría por Ambiente"),
                categoria=value(row, "categoria"),
                color=value(row, "color"),
                precio=safe_int(value(row, "precio"), 0),
                stock=safe_int(value(row, "stock"), 0),
                despacho=value(row, "despacho"),
                retiro=value(row, "retiro"),
                link_producto=value(row, "link_producto"),
                link_imagen=value(row, "link_imagen"),
                activo=value(row, "activo"),
            )
            if product.producto_norm:
                parsed.append(product)
        return parsed
