from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from app.catalog import CatalogService, Product
from app.db import Database
from app.nlp import classify_intent, parse_checkout_data, parse_selection
from app.sheets import GoogleSheets
from app import templates
from app.utils import generate_order_code, now_iso


@dataclass
class FlowResponse:
    text: str
    parse_mode: str | None = "Markdown"


class BotFlow:
    def __init__(self, db: Database, catalog: CatalogService, sheets: GoogleSheets, settings) -> None:
        self.db = db
        self.catalog = catalog
        self.sheets = sheets
        self.settings = settings

    def handle(self, user: dict[str, str], text: str) -> FlowResponse:
        user_id = user["id"]
        session = self.db.get_session(user_id)
        state = session["state"]

        incoming = text.strip()
        incoming_norm = incoming.lower().strip()

        self.db.log_message(user_id, "user", incoming, state)
        self.sheets.append_row(self.settings.SHEET_LOG_TAB, [now_iso(), user_id, "user", state, incoming])

        if incoming_norm in {"/start", "start", "menu", "inicio"}:
            return self._to_menu(user, session)

        if incoming_norm in {"/cancel", "cancelar", "cancel"}:
            return self._cancel_checkout(user, session)

        if state == "checkout":
            response = self._handle_checkout_state(user, session, incoming)
            self._log_bot(user_id, response.text, "checkout")
            return response

        intent = classify_intent(incoming)
        if intent == "greeting":
            response = self._to_menu(user, session)
        elif intent == "catalog":
            response = self._show_catalog_link(user, session)
        elif intent == "human":
            response = self._to_human(user, session)
        elif intent == "claim":
            response = self._save_claim(user, session, incoming)
        elif state == "resultados":
            response = self._handle_results_state(user, session, incoming)
        elif state == "detalle" and incoming_norm == "comprar":
            response = self._start_checkout(user, session)
        elif incoming_norm in {"1", "ver catalogo", "ver catálogo"}:
            response = self._show_catalog_link(user, session)
        elif incoming_norm in {"2", "buscar", "cotizar"}:
            response = self._start_search(user, session)
        elif incoming_norm in {"3", "hablar con humano"}:
            response = self._to_human(user, session)
        else:
            response = self._search_products(user, session, incoming)

        self._log_bot(user_id, response.text, self.db.get_session(user_id)["state"])
        return response

    def _log_bot(self, user_id: str, text: str, state: str) -> None:
        self.db.log_message(user_id, "bot", text, state)
        self.sheets.append_row(self.settings.SHEET_LOG_TAB, [now_iso(), user_id, "bot", state, text])

    def _save_session(self, user: dict[str, str], state: str, selected_product_id: str | None, last_results: list[dict[str, Any]], checkout: dict[str, Any]) -> None:
        self.db.upsert_session(
            user_id=user["id"],
            username=user.get("username", ""),
            full_name=user.get("full_name", ""),
            state=state,
            selected_product_id=selected_product_id,
            last_results=last_results,
            checkout=checkout,
        )

    def _to_menu(self, user: dict[str, str], session: dict[str, Any]) -> FlowResponse:
        self._save_session(user, "menu", None, session.get("last_results", []), {})
        return FlowResponse(templates.MENU, parse_mode=None)

    def _show_catalog_link(self, user: dict[str, str], session: dict[str, Any]) -> FlowResponse:
        self._save_session(user, "catalogo_link", session.get("selected_product_id"), session.get("last_results", []), session.get("checkout", {}))
        return FlowResponse(templates.CATALOG_LINK, parse_mode=None)

    def _start_search(self, user: dict[str, str], session: dict[str, Any]) -> FlowResponse:
        self._save_session(user, "buscando", None, session.get("last_results", []), session.get("checkout", {}))
        return FlowResponse(templates.search_prompt(), parse_mode=None)

    def _search_products(self, user: dict[str, str], session: dict[str, Any], query: str) -> FlowResponse:
        if not query.strip():
            self._save_session(user, "menu", None, session.get("last_results", []), session.get("checkout", {}))
            return FlowResponse(templates.fallback(), parse_mode=None)

        results = self.catalog.search(query)
        if not results:
            self._save_session(user, "buscando", None, [], session.get("checkout", {}))
            return FlowResponse(templates.no_results(query), parse_mode=None)

        serialized = [asdict(item) for item in results]
        self._save_session(user, "resultados", None, serialized, session.get("checkout", {}))
        return FlowResponse(templates.render_results(results), parse_mode=None)

    def _handle_results_state(self, user: dict[str, str], session: dict[str, Any], text: str) -> FlowResponse:
        selection = parse_selection(text, self.settings.MAX_RESULTS)
        if selection is None:
            return self._search_products(user, session, text)

        results = session.get("last_results", [])
        idx = selection - 1
        if idx < 0 or idx >= len(results):
            return FlowResponse("Selecciona un número válido.", parse_mode=None)

        product = Product(**results[idx])
        self._save_session(user, "detalle", product.producto_id, results, session.get("checkout", {}))
        return FlowResponse(templates.render_detail(product))

    def _start_checkout(self, user: dict[str, str], session: dict[str, Any]) -> FlowResponse:
        if not session.get("selected_product_id"):
            self._save_session(user, "menu", None, session.get("last_results", []), {})
            return FlowResponse("Primero selecciona un producto.", parse_mode=None)

        checkout_data = {"delivery": "", "commune": "", "payment": ""}
        self._save_session(user, "checkout", session.get("selected_product_id"), session.get("last_results", []), checkout_data)
        return FlowResponse(templates.checkout_intro(), parse_mode=None)

    def _handle_checkout_state(self, user: dict[str, str], session: dict[str, Any], text: str) -> FlowResponse:
        incoming_norm = text.lower().strip()
        checkout = session.get("checkout", {}) or {}

        if incoming_norm == "editar":
            checkout = {"delivery": "", "commune": "", "payment": ""}
            self._save_session(user, "checkout", session.get("selected_product_id"), session.get("last_results", []), checkout)
            return FlowResponse(templates.checkout_intro(), parse_mode=None)

        if incoming_norm == "confirmar":
            return self._confirm_checkout(user, session)

        parsed = parse_checkout_data(text)
        checkout.update({k: v for k, v in parsed.items() if v})

        delivery = checkout.get("delivery") or None
        commune = checkout.get("commune") or None
        payment = checkout.get("payment") or None

        self._save_session(user, "checkout", session.get("selected_product_id"), session.get("last_results", []), checkout)

        if not delivery or not payment or (delivery == "Despacho" and not commune):
            return FlowResponse(templates.checkout_missing(delivery, commune, payment), parse_mode=None)

        product = self.catalog.get_by_id(session.get("selected_product_id"))
        if not product:
            return FlowResponse("Producto no disponible. Vuelve a buscar, por favor.", parse_mode=None)

        return FlowResponse(
            templates.checkout_summary(product, delivery, commune or "No aplica", payment),
            parse_mode=None,
        )

    def _confirm_checkout(self, user: dict[str, str], session: dict[str, Any]) -> FlowResponse:
        checkout = session.get("checkout", {}) or {}
        delivery = checkout.get("delivery")
        payment = checkout.get("payment")
        commune = checkout.get("commune") or "No aplica"

        if not delivery or not payment or (delivery == "Despacho" and not checkout.get("commune")):
            return FlowResponse(templates.checkout_missing(delivery, checkout.get("commune"), payment), parse_mode=None)

        product = self.catalog.get_by_id(session.get("selected_product_id"))
        if not product:
            self._save_session(user, "menu", None, [], {})
            return FlowResponse("No pude completar la compra porque el producto cambió. Intenta nuevamente.", parse_mode=None)

        order_code = generate_order_code()
        self.db.create_order(
            order_code=order_code,
            user_id=user["id"],
            product_id=product.producto_id,
            product_name=product.producto_norm,
            price=product.precio,
            delivery=delivery,
            commune=commune,
            payment=payment,
            status="confirmada",
        )

        self.sheets.append_row(
            self.settings.SHEET_ORDERS_TAB,
            [
                now_iso(),
                order_code,
                user["id"],
                user.get("full_name", ""),
                product.producto_id,
                product.producto_norm,
                product.precio,
                delivery,
                commune,
                payment,
                "confirmada",
            ],
        )

        self.sheets.append_row(
            self.settings.SHEET_CLIENTS_TAB,
            [now_iso(), user["id"], user.get("username", ""), user.get("full_name", "")],
        )

        self.sheets.append_row(
            self.settings.SHEET_EVENTS_TAB,
            [now_iso(), user["id"], "order_confirmed", order_code],
        )

        self._save_session(user, "menu", None, [], {})
        return FlowResponse(templates.order_success(order_code))

    def _cancel_checkout(self, user: dict[str, str], session: dict[str, Any]) -> FlowResponse:
        self._save_session(user, "menu", None, session.get("last_results", []), {})
        return FlowResponse("❌ Checkout cancelado. Volvemos al menú.\n\n" + templates.MENU, parse_mode=None)

    def _to_human(self, user: dict[str, str], session: dict[str, Any]) -> FlowResponse:
        self._save_session(user, "humano", session.get("selected_product_id"), session.get("last_results", []), session.get("checkout", {}))
        self.sheets.append_row(self.settings.SHEET_EVENTS_TAB, [now_iso(), user["id"], "human_handoff", ""])
        return FlowResponse(templates.human_handoff(), parse_mode=None)

    def _save_claim(self, user: dict[str, str], session: dict[str, Any], message: str) -> FlowResponse:
        self.sheets.append_row(self.settings.SHEET_CLAIMS_TAB, [now_iso(), user["id"], user.get("full_name", ""), message])
        self._save_session(user, "menu", session.get("selected_product_id"), session.get("last_results", []), session.get("checkout", {}))
        return FlowResponse(templates.claim_saved(), parse_mode=None)
