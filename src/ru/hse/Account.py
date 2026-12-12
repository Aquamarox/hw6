from typing import Dict, Optional, Tuple

from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.OperationResponse import OperationResponse

_FloatCodes = Tuple[int, ...]


class Account:
    def __init__(self, login):
        self.storage: Optional[IAccountDataSource] = None
        self.login = login
        self.active_session: Optional[int] = None

    def get_login(self) -> str:
        return self.login

    def get_active_session(self):
        return self.active_session

    @staticmethod
    def _interpret(
        response: OperationResponse,
        fixed: Dict[int, OperationResponse],
        float_codes: _FloatCodes,
    ) -> OperationResponse:
        """Преобразует ответ хранилища в ответ аккаунта."""
        if response.code in fixed:
            return fixed[response.code]
        if response.code == OperationResponse.UNDEFINED_ERROR:
            return response
        if response.code in float_codes and isinstance(response.body, float):
            return OperationResponse(response.code, response.body)
        return OperationResponse(OperationResponse.INCORRECT_RESPONSE, response)

    def withdraw(self, amount):
        if self.storage is None:
            return OperationResponse.CONNECTION_ERROR_RESPONSE
        if self.active_session is None:
            return OperationResponse.NOT_LOGGED_RESPONSE

        response = self.storage.withdraw(self.login, self.active_session, amount)
        fixed = {
            OperationResponse.CONNECTION_ERROR: (
                OperationResponse.CONNECTION_ERROR_RESPONSE
            ),
            OperationResponse.INCORRECT_SESSION: (
                OperationResponse.INCORRECT_SESSION_RESPONSE
            ),
            OperationResponse.NOT_LOGGED: OperationResponse.NOT_LOGGED_RESPONSE,
        }
        float_codes = (OperationResponse.NO_MONEY, OperationResponse.SUCCEED)
        return self._interpret(response, fixed, float_codes)

    def deposit(self, amount):
        if self.storage is None:
            return OperationResponse.CONNECTION_ERROR_RESPONSE
        if self.active_session is None:
            return OperationResponse.NOT_LOGGED_RESPONSE

        response = self.storage.deposit(self.login, self.active_session, amount)
        fixed = {
            OperationResponse.CONNECTION_ERROR: (
                OperationResponse.CONNECTION_ERROR_RESPONSE
            ),
            OperationResponse.NOT_LOGGED: OperationResponse.NOT_LOGGED_RESPONSE,
        }
        return self._interpret(response, fixed, (OperationResponse.SUCCEED,))

    def get_balance(self):
        if self.storage is None:
            return OperationResponse.CONNECTION_ERROR_RESPONSE
        if self.active_session is None:
            return OperationResponse.NOT_LOGGED_RESPONSE

        response = self.storage.get_balance(self.login, self.active_session)
        fixed = {
            OperationResponse.CONNECTION_ERROR: (
                OperationResponse.CONNECTION_ERROR_RESPONSE
            ),
            OperationResponse.NOT_LOGGED: OperationResponse.NOT_LOGGED_RESPONSE,
            OperationResponse.INCORRECT_SESSION: OperationResponse(
                OperationResponse.INCORRECT_SESSION
            ),
        }
        return self._interpret(response, fixed, (OperationResponse.SUCCEED,))

    def init_data_storage(self, accounts_data):
        self.storage = accounts_data
