from app.catalog import Product


WELCOME = """✨ Bienvenido/a a Diademas Boutique ✨
¿Qué te gustaría hacer?

1️⃣ Ver catálogo
2️⃣ Buscar / Cotizar
3️⃣ Hablar con humano"""

MENU = WELCOME

CATALOG_LINK = "🛍️ Puedes ver nuestro catálogo aquí:\nhttps://diademas.cl/"


def search_prompt() -> str:
    return "🔎 Cuéntame qué buscas (ej: velador, rack tv, comedor)."


def no_results(query: str) -> str:
    return f"😕 No encontré resultados para: {query}\nPrueba con otro término."


def render_results(products: list[Product]) -> str:
    lines = ["✨ Encontré estas opciones:"]
    for idx, product in enumerate(products, start=1):
        lines.append(f"{idx}. {product.producto_norm} · {product.precio_clp} · stock: {product.stock}")
    lines.append("\nEscribe el número para ver detalle.")
    return "\n".join(lines)


def render_detail(product: Product) -> str:
    return (
        f"🪄 *{product.producto_norm}*\n"
        f"Precio: {product.precio_clp}\n"
        f"Stock: {product.stock}\n"
        f"Despacho: {product.despacho or 'No informado'}\n"
        f"Retiro: {product.retiro or 'No informado'}\n"
        f"Link: {product.link_producto or '-'}\n\n"
        "Escribe *comprar* para iniciar checkout o *menu* para volver."
    )


def checkout_intro() -> str:
    return (
        "🧾 Vamos con tu compra.\n"
        "Indica: Entrega + Comuna (si aplica) + Pago\n"
        "Ejemplos:\n"
        "• Despacho, Gorbea, Transferencia\n"
        "• retiro webpay"
    )


def checkout_missing(delivery: str | None, commune: str | None, payment: str | None) -> str:
    missing = []
    if not delivery:
        missing.append("• Entrega: Despacho o Retiro")
    if delivery == "Despacho" and not commune:
        missing.append("• Comuna")
    if not payment:
        missing.append("• Pago: Transferencia / Webpay / Efectivo")
    return "Falta completar:\n" + "\n".join(missing)


def checkout_summary(product: Product, delivery: str, commune: str, payment: str) -> str:
    return (
        "✅ Resumen de compra\n"
        f"Producto: {product.producto_norm}\n"
        f"Precio: {product.precio_clp}\n"
        f"Entrega: {delivery}\n"
        f"Comuna: {commune}\n"
        f"Pago: {payment}\n\n"
        "Escribe *confirmar*, *editar* o */cancel*."
    )


def order_success(order_code: str) -> str:
    return (
        f"🎉 ¡Compra confirmada!\n"
        f"Tu orden: *{order_code}*\n"
        "Te contactaremos pronto para coordinar."
    )


def human_handoff() -> str:
    return "👩‍💼 Te derivé con un asesor humano. Te responderemos pronto."


def claim_saved() -> str:
    return "📝 Tu reclamo fue registrado. Un ejecutivo te contactará."


def fallback() -> str:
    return "No te entendí 😅\n1️⃣ Ver catálogo\n2️⃣ Buscar / Cotizar\n3️⃣ Hablar con humano"
