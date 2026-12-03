"""Интеграционные тесты ClientApp."""

import random
import string
from unittest.mock import MagicMock

import pytest

from enki.apps.clientapp.clientapp import ClientApp, ClientappLoginResult
from enki.kbeenum import ClientType, ComponentType
from tests.data.descr import description, eserializer, kbenginexml
from tests.itests.app_mocks.baseapp_mock import BaseappMock
from tests.itests.app_mocks.loginapp_mock import LoginappMock


class TestClientAppLoginITest:
    """Интеграционные тесты ClientApp.login (loginapp + baseapp mock)."""

    @pytest.mark.timeout(15)
    async def test_clientapp_login_success(
        self,
        loginapp_fixture: LoginappMock,
        baseapp_fixture: BaseappMock,
    ) -> None:
        """Полный сценарий: ClientApp.login -> успешный вход."""
        account_name = "".join(
            random.choices(string.ascii_letters + string.digits, k=10)
        )
        password = "".join(random.choices(string.ascii_letters + string.digits, k=10))
        loginapp_fixture.account_name = account_name
        loginapp_fixture.password = password

        client_app = ClientApp(
            loginapp_addr=loginapp_fixture.tcp_addr,
            client_component_type=ComponentType.CLIENT,
            client_type=ClientType.LINUX,
            wait_response_seconds=5,
            server_tick_period=0.1,
            force_login=True,
            entity_desc_by_uid=description.DESC_BY_UID,
            entity_serializer_cls_by_name=eserializer.SERIAZER_BY_ECLS_NAME,
            kbenginexml=kbenginexml.root(),
        )
        start_res = await client_app.start()
        assert start_res.success

        client_app.set_game_layer(game_layer=MagicMock())

        try:
            result: ClientappLoginResult = await client_app.login(
                account_name=account_name,
                password=password,
                client_data=b"test_client_data",
                entitydefs_hash=loginapp_fixture.entity_def_md5,
                force_login=True,
                wait_seconds=5,
            )

            assert result.success is True
            assert result.result is None
        finally:
            client_app.stop()
            await client_app.wait_until_stop()
