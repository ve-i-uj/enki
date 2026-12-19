import time

import pytest

from enki.apps import clientapp
from enki.kbeenum import ClientType, ComponentType
from tests.app_mocks.baseapp_mock import BaseappMock
from tests.app_mocks.loginapp_mock import LoginappMock
from tests.data import entities
from tests.data.descr import description, eserializer, kbenginexml


@pytest.fixture
def started_clientapp(
    loginapp_fixture: LoginappMock,
    baseapp_fixture: BaseappMock,
):
    """Запускает clientapp и ждёт установки соединения.

    Используется тестами, которым нужен уже подключённый клиент.
    Остановка клиента происходит автоматически после теста.
    """
    clientapp.start(
        loginapp_addr=loginapp_fixture.tcp_addr,
        client_component_type=ComponentType.CLIENT,
        client_type=ClientType.LINUX,
        wait_response_seconds=20,
        game_entities=entities.ENTITY_CLS_BY_NAME,
        server_tick_period=28,
        entity_descriptions=description.DESC_BY_UID,
        entity_serializers=eserializer.SERIAZER_BY_ECLS_NAME,
        kbenginexml_root=kbenginexml.root(),
    )

    end_time = time.time() + 10
    while time.time() < end_time:
        _ = clientapp.sync_layers()
        if clientapp.get_is_connected():
            break

    assert clientapp.get_is_connected(), "clientapp не подключился за отведённое время"

    yield

    clientapp.stop()
