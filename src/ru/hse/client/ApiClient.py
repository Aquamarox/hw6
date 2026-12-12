import socket
from typing import Any, Dict
from urllib.parse import urlparse

import requests

from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.OperationResponse import OperationResponse

REQUEST_TIMEOUT_SECONDS = 10
PING_TIMEOUT_SECONDS = 1.0
DEFAULT_PING_PORT = 80


class ApiClient(IAccountDataSource, IAuthorizationSource):
    def __init__(self, url):
        self.connection_uri = url

    def _post(self, path: str, body: Dict[str, Any]) -> OperationResponse:
        """Отправляет POST-запрос и преобразует ответ сервера."""
        headers = {"Content-Type": "application/json"}
        try:
            response = requests.post(
                f"{self.connection_uri}{path}",
                json=body,
                headers=headers,
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            return OperationResponse.from_string(response.text)
        except requests.ConnectionError as ce:
            return OperationResponse(OperationResponse.CONNECTION_ERROR, str(ce))
        except Exception as e:
            return OperationResponse(OperationResponse.UNDEFINED_ERROR, str(e))

    def withdraw(self, login: str, session: int, balance: float) -> OperationResponse:
        body = {"login": login, "session": session, "amount": balance}
        return self._post("/account/withdraw", body)

    def deposit(self, login: str, session: int, balance: float) -> OperationResponse:
        body = {"login": login, "session": session, "amount": balance}
        return self._post("/account/deposit", body)

    def get_balance(self, login: str, session: int) -> OperationResponse:
        return self._post("/account/balance", {"login": login, "session": session})

    def register(self, login: str, password: str) -> OperationResponse:
        return self._post("/register", {"login": login, "password": password})

    def login(self, login: str, password: str) -> OperationResponse:
        return self._post("/login", {"login": login, "password": password})

    def logout(self, login: str, active_session: int) -> OperationResponse:
        return self._post(
            "/account/logout", {"login": login, "session": active_session}
        )

    def ping(self, host: str, retry_count: int) -> bool:
        """Проверяет доступность хоста TCP-соединением (без вызова shell)."""
        port = urlparse(self.connection_uri).port or DEFAULT_PING_PORT
        for _ in range(max(retry_count, 1)):
            try:
                with socket.create_connection((host, port), PING_TIMEOUT_SECONDS):
                    return True
            except OSError:
                continue
        return False
