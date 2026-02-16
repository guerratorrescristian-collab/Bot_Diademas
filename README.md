# Diademas Boutique Bot

Bot de Telegram para ventas automatizadas con catálogo en Google Sheets, persistencia en SQLite y flujo de checkout.

## Requisitos

- Python 3.11+
- Token de Telegram Bot
- Service Account de Google con acceso a la planilla

## Instalación (Linux/macOS)

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m app.main
```

## Instalación (Windows PowerShell)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python -m app.main
```

## Estructura

- `app/main.py`: entrypoint y handlers de Telegram.
- `app/flow.py`: lógica de estados y checkout.
- `app/catalog.py`: lectura y búsqueda de catálogo.
- `app/sheets.py`: integración Google Sheets resiliente.
- `app/db.py`: persistencia SQLite.
- `app/nlp.py`: sinónimos y parseo de mensajes.
- `app/templates.py`: mensajes UX.
