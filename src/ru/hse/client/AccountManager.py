from collections import deque
from threading import Lock
from typing import Callable, Deque, Dict, List, Optional, Tuple

from ru.hse.Account import Account
from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.OperationException import OperationException
from ru.hse.OperationResponse import OperationResponse

_Codes = Tuple[int, ...]

_REGISTER_PASSTHROUGH: _Codes = (
    OperationResponse.CONNECTION_ERROR,
    OperationResponse.UNDEFINED_ERROR,
    OperationResponse.ALREADY_INITIATED,
)
_LOGIN_PASSTHROUGH: _Codes = (
    OperationResponse.CONNECTION_ERROR,
    OperationResponse.UNDEFINED_ERROR,
    OperationResponse.NO_USER_INCORRECT_PASSWORD,
    OperationResponse.ALREADY_LOGGED,
)
_REGISTER_REPORTED: _Codes = (
    OperationResponse.CONNECTION_ERROR,
    OperationResponse.UNDEFINED_ERROR,
    OperationResponse.INCORRECT_RESPONSE,
    OperationResponse.ALREADY_LOGGED,
)
_LOGIN_REPORTED: _Codes = (
    OperationResponse.CONNECTION_ERROR,
    OperationResponse.UNDEFINED_ERROR,
    OperationResponse.NO_USER_INCORRECT_PASSWORD,
    OperationResponse.INCORRECT_RESPONSE,
    OperationResponse.ALREADY_LOGGED,
)
_LOGOUT_PASSTHROUGH: _Codes = (
    OperationResponse.SUCCEED,
    OperationResponse.CONNECTION_ERROR,
    OperationResponse.UNDEFINED_ERROR,
    OperationResponse.NOT_LOGGED,
    OperationResponse.INCORRECT_SESSION,
)
_LOGOUT_REPORTED: _Codes = (
    OperationResponse.CONNECTION_ERROR,
    OperationResponse.UNDEFINED_ERROR,
    OperationResponse.NOT_LOGGED,
    OperationResponse.INCORRECT_SESSION,
    OperationResponse.INCORRECT_RESPONSE,
)


def _incorrect(response: OperationResponse) -> OperationResponse:
    return OperationResponse(OperationResponse.INCORRECT_RESPONSE, response)


class AccountManager:
    def __init__(
        self, serv: IAuthorizationSource, server_accounts_data: IAccountDataSource
    ):
        self.server_auth_data: Optional[IAuthorizationSource] = None
        self.server_accounts_data: Optional[IAccountDataSource] = None
        self.exceptions_list: Deque[OperationException] = deque()
        self.accounts_lock = Lock()
        self.exceptions_lock = Lock()
        self.active_accounts: Dict[str, Account] = {}
        self.init(serv, server_accounts_data)

    @staticmethod
    def get_encoded_password(password: Optional[str] = None) -> Optional[str]:
        return f"encoded_{password}" if password else None

    def init(self, auth_source: IAuthorizationSource, data_source: IAccountDataSource):
        if self.server_auth_data or self.server_accounts_data:
            raise OperationException(
                OperationResponse(code=OperationResponse.ALREADY_INITIATED)
            )
        if not auth_source or not data_source:
            raise OperationException(
                OperationResponse(code=OperationResponse.NULL_ARGUMENT)
            )
        self.server_auth_data = auth_source
        self.server_accounts_data = data_source

    def _auth_source(self) -> IAuthorizationSource:
        if self.server_auth_data is None:
            raise OperationException(
                OperationResponse(code=OperationResponse.NULL_ARGUMENT)
            )
        return self.server_auth_data

    def _report(self, response: OperationResponse) -> None:
        self.register_exception(OperationException(response))

    def _report_failure(self, response: OperationResponse, reported: _Codes) -> None:
        """Регистрирует ошибку как есть либо оборачивает неожиданный код."""
        if response.code in reported:
            self._report(response)
        else:
            self._report(_incorrect(response))

    def _authenticate(
        self,
        login: str,
        password: str,
        call: Callable[[str, Optional[str]], OperationResponse],
        reported: _Codes,
        busy: Callable[[Account], OperationResponse],
    ) -> Optional[Account]:
        if not login or not password:
            self._report(OperationResponse(code=OperationResponse.NULL_ARGUMENT))
            return None

        with self.accounts_lock:
            active_account = self.active_accounts.get(login)
            if active_account:
                self._report(busy(active_account))
                return None

            response = call(login, self.get_encoded_password(password))
            if response.code != OperationResponse.SUCCEED:
                self._report_failure(response, reported)
                return None
            account = response.body
            self.active_accounts[login] = account
            return account

    def register(self, login: str, password: str) -> Optional[Account]:
        return self._authenticate(
            login,
            password,
            self.call_register,
            _REGISTER_REPORTED,
            lambda _: OperationResponse(code=OperationResponse.ALREADY_INITIATED),
        )

    def login(self, login: str, password: str) -> Optional[Account]:
        return self._authenticate(
            login,
            password,
            self.call_login,
            _LOGIN_REPORTED,
            lambda acc: OperationResponse(
                code=OperationResponse.ALREADY_LOGGED, body=acc.active_session
            ),
        )

    def _open_account(
        self,
        login: str,
        response: OperationResponse,
        passthrough: _Codes,
        nonzero_session: bool,
    ) -> OperationResponse:
        """Создаёт аккаунт по успешному ответу авторизации."""
        if response.code != OperationResponse.SUCCEED:
            return response if response.code in passthrough else _incorrect(response)
        answer = response.body
        if not isinstance(answer, int) or (nonzero_session and not answer):
            return _incorrect(response)
        account = Account(login)
        account.active_session = answer
        account.init_data_storage(self.server_accounts_data)
        return OperationResponse(code=OperationResponse.SUCCEED, body=account)

    def call_register(self, login: str, password: Optional[str]) -> OperationResponse:
        response = self._auth_source().register(login, password or "")
        return self._open_account(login, response, _REGISTER_PASSTHROUGH, True)

    def call_login(self, login: str, password: Optional[str]) -> OperationResponse:
        response = self._auth_source().login(login, password or "")
        return self._open_account(login, response, _LOGIN_PASSTHROUGH, False)

    def call_logout(self, account: Account) -> OperationResponse:
        session = account.get_active_session()
        if not session:
            return OperationResponse(code=OperationResponse.NOT_LOGGED)
        response = self._auth_source().logout(account.get_login(), session)
        if response.code in _LOGOUT_PASSTHROUGH:
            return response
        return _incorrect(response)

    def logout(self, account: Account) -> bool:
        if not account or not account.get_login():
            self._report(OperationResponse(code=OperationResponse.NULL_ARGUMENT))
            return False
        active_account = self.active_accounts.get(account.get_login())
        if not active_account:
            self._report(OperationResponse(code=OperationResponse.NOT_LOGGED))
            return False
        response = self.call_logout(active_account)
        if response.code == OperationResponse.SUCCEED:
            del self.active_accounts[account.get_login()]
            return True
        self._report_failure(response, _LOGOUT_REPORTED)
        return False

    def register_exception(self, exception: OperationException):
        with self.exceptions_lock:
            self.exceptions_list.append(exception)

    def get_exceptions(self) -> List[OperationException]:
        with self.exceptions_lock:
            return list(self.exceptions_list)  # Return a copy to avoid modification
