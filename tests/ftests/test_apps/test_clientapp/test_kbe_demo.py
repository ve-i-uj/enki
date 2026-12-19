"""Тест на вход в игровой мир в kbe-demo (т.е. подключение к серверу и начало игры)."""

import random
import string
import time
import typing
from typing import override

import pytest

from enki import settings
from enki.apps import clientapp
from enki.apps.clientapp import KBEngine
from enki.apps.clientapp.iclientapp import IGameLayerEvents
from enki.kbeenum import ClientType, ComponentType
from enki.kbetype.pytypes.basic_data_types import KBEUInt8, KBEUInt64, KBEUnicode
from enki.novalue import NoValue
from tests.app_mocks.baseapp_mock import BaseappMock
from tests.app_mocks.loginapp_mock import LoginappMock
from tests.conftest import is_real_kbengine_baseapp, is_real_kbengine_loginapp
from tests.data import entities
from tests.data.descr import description, eserializer, kbenginexml

if typing.TYPE_CHECKING:
    from tests.data.entities.account import Account


class TestEnterWorld:
    """Тест входа в игровой мир для KBEngine v2.5.12 + kbe-demo v2.5.1 ."""

    @pytest.mark.skipif(
        not is_real_kbengine_loginapp() and not is_real_kbengine_baseapp(),
        reason="Only for real Baseapp and Loginapp",
    )
    @pytest.mark.timeout(200)
    def test(
        self,
        loginapp_fixture: LoginappMock,
        baseapp_fixture: BaseappMock,
    ):

        class GameLayerEvents(IGameLayerEvents):

            def __init__(self) -> None:
                super().__init__()
                self.account_is_created = False
                self.account_is_loged_in = False

            @override
            def on_login(
                self,
                account_name: str,
                password: str,
                success: bool,
                reason: str,
            ) -> None:
                self.account_is_loged_in = success

            @override
            def on_bind_account_email(self, success: bool, reason: str) -> None:
                pass

            @override
            def on_relogin(self, success: bool, reason: str) -> None:
                pass

            @override
            def on_create_account(
                self, success: bool, data: bytes, reason: str
            ) -> None:
                self.account_is_created = success

            @override
            def on_reset_password(self, success: bool, reason: str) -> None:
                pass

            @override
            def on_set_new_password(
                self, success: bool, newpassword: str, reason: str
            ) -> None:
                pass

        game_events_cbs = GameLayerEvents()

        # Set logging level
        # log.setup_root_logger(logging.getLevelName(logging.DEBUG))
        # Run network logic in a separate thread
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
            game_events_cbs=game_events_cbs,
        )

        end_time = time.time() + 10
        while time.time() < end_time:
            _ = clientapp.sync_layers()
            if clientapp.get_is_connected():
                break

        assert (
            clientapp.get_is_connected()
        ), "clientapp не запустился за отведённое время"

        # Без этого новый случайный аккаунт не создастся
        assert settings.FORCE_LOGIN is True

        account_name = "".join(
            random.choices(string.ascii_letters + string.digits, k=10)
        )
        password = "".join(
            random.choices(population=string.ascii_letters + string.digits, k=10)
        )

        KBEngine.createAccount(account_name, password)
        end_time = time.time() + 10
        while time.time() < end_time:
            _ = clientapp.sync_layers()
            if game_events_cbs.account_is_created:
                break

        assert game_events_cbs.account_is_created

        loginapp_fixture.account_name = account_name
        loginapp_fixture.password = password

        baseapp_fixture.account_name = account_name
        baseapp_fixture.password = password

        # Логинимся новым аккаунтом
        KBEngine.login(account_name, password)
        end_time = time.time() + 10
        while time.time() < end_time:
            _ = clientapp.sync_layers()
            if KBEngine.player() is not None:
                break

        assert game_events_cbs.account_is_loged_in

        acc = KBEngine.player()
        assert acc is not None
        assert acc.className == "Account"

        acc = typing.cast("Account", acc)

        acc.base.reqAvatarList()
        _ = clientapp.sync_layers()

        if acc.current_avatar_dbid == NoValue.NO_ID:
            acc.base.reqCreateAvatar(
                uint8_0=KBEUInt8(1), unicode_1=KBEUnicode(f"test_bot_{acc.id}")
            )
            _ = clientapp.sync_layers(0.1)

            acc.base.reqAvatarList()
            end_time = time.time() + 10
            while time.time() < end_time:
                _ = clientapp.sync_layers()

                if acc.current_avatar_dbid != NoValue.NO_ID:
                    break

        assert acc.current_avatar_dbid != NoValue.NO_ID

        acc.base.selectAvatarGame(KBEUInt64(acc.current_avatar_dbid))

        # И дальше бесконечный поток сообщений

        try:
            while clientapp.get_is_connected():
                _ = clientapp.sync_layers()
        except KeyboardInterrupt:
            clientapp.stop()
