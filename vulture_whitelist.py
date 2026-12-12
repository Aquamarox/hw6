"""Белый список vulture. Каждая группа объяснена в аналитической части отчёта."""

from unittest.mock import Mock

from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.client.ApiClient import ApiClient
from ru.hse.client.Client import Client

# --- 1. src: ложные срабатывания ------------------------------------------
IAuthorizationSource.ping  # абстрактный метод публичного интерфейса
ApiClient.ping  # реализация интерфейса IAuthorizationSource
Client.get_account_manager  # используется в tests/ (тестовый хук)

# --- 2. tests: ложные срабатывания на моках и фикстурах -------------------
_mock = Mock()
_mock.return_value  # настройка поведения Mock: auth_source.login.return_value = ...
_mock.side_effect  # то же: data_source.get_balance.side_effect = ...
server_for_tests  # pytest-фикстура (autouse), вызывается фреймворком

# --- 3. tests: реальный «мёртвый» код, оставлен намеренно ------------------
# Тесты — эталон преподавателя (перенос с Java), правки в них не вносились.
encoded_password  # локальная переменная, значение нигде не читается (28 мест)
encodedIncorrect  # то же (3 места)
manager  # то же (1 место)
_mock.activeSession  # тест пишет в несуществующий атрибут (должен быть active_session)