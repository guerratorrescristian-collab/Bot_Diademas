from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from tenacity import retry, stop_after_attempt, wait_fixed

LOGGER = logging.getLogger(__name__)


class GoogleSheets:
    def __init__(self, spreadsheet_id: str, credentials_path: str) -> None:
        self.spreadsheet_id = spreadsheet_id
        self.credentials_path = credentials_path
        self._service = None
        self._enabled = bool(spreadsheet_id and Path(credentials_path).exists())
        if not self._enabled:
            LOGGER.warning("GoogleSheets disabled: missing sheet id or credentials file.")

    def _get_service(self):
        if not self._enabled:
            return None
        if self._service is None:
            scopes = ["https://www.googleapis.com/auth/spreadsheets"]
            credentials = Credentials.from_service_account_file(self.credentials_path, scopes=scopes)
            self._service = build("sheets", "v4", credentials=credentials, cache_discovery=False)
        return self._service

    @retry(stop=stop_after_attempt(3), wait=wait_fixed(1), reraise=True)
    def read_range(self, range_name: str) -> list[list[Any]]:
        service = self._get_service()
        if service is None:
            return []
        try:
            response = (
                service.spreadsheets()
                .values()
                .get(spreadsheetId=self.spreadsheet_id, range=range_name)
                .execute()
            )
            return response.get("values", [])
        except Exception:
            LOGGER.exception("GoogleSheets read failed for range %s", range_name)
            raise

    def append_row(self, tab_name: str, row: list[Any]) -> None:
        service = self._get_service()
        if service is None:
            return
        try:
            (
                service.spreadsheets()
                .values()
                .append(
                    spreadsheetId=self.spreadsheet_id,
                    range=f"{tab_name}!A:Z",
                    valueInputOption="USER_ENTERED",
                    insertDataOption="INSERT_ROWS",
                    body={"values": [row]},
                )
                .execute()
            )
        except Exception:
            LOGGER.exception("GoogleSheets append failed for tab %s", tab_name)

    def safe_read_range(self, range_name: str) -> list[list[Any]]:
        try:
            return self.read_range(range_name)
        except Exception:
            return []
