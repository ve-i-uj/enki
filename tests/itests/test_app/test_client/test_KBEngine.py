"""Интеграционны тесты на публичный интерфейс модуля KBEngine.

Тесты осуществляются при подключении к kbe_demo_assets . Тесты находятся
в игровом трэде. Сетевой трэд инициализируется вместе с Энки.
"""

import asyncio
import logging
import random
import string
import time
from queue import Queue
from threading import Thread
from unittest.mock import MagicMock

import pytest

from enki import settings
from enki.apps.clientapp.clientapp import ClientApp
from enki.apps.clientapp.KBEngine import KBEngine
from enki.apps.clientapp.layer import ilayer
from enki.apps.clientapp.layer.thlayer import (
    QueueCallbackItem,
    ThreadedGameLayer,
    ThreadedNetLayer,
)
from enki.kbeenum import ClientType, ComponentType
from enki.kbetype.pytypes.basic_data_types import KBEString
from enki.novalue import NoValue
from tests.data import entities
from tests.data.descr import description, eserializer, gameentity, kbenginexml
from tests.itests.app_mocks.baseapp_mock import BaseappMock
from tests.itests.app_mocks.loginapp_mock import LoginappMock
from tests.itests.conftest import is_real_kbengine_baseapp, is_real_kbengine_loginapp

logger = logging.getLogger(__name__)


class TestKBEngine:
    """Проверка работы модуля KBEngine."""

    @pytest.mark.timeout(15)
    def test_login(
        self,
        loginapp_fixture: LoginappMock,
        baseapp_fixture: BaseappMock,
    ):
        """Должен придти ответ об успешном подключении.

        Движение вызовов:
            Game -> Net -> Server -> Net -> Game

        Game и Net - в разных трэдах
        """
        queue: Queue[QueueCallbackItem] = Queue()
        game_layer = ThreadedGameLayer({}, queue)

        client_app = ClientApp(
            loginapp_addr=loginapp_fixture.tcp_addr,
            client_component_type=ComponentType.CLIENT,
            client_type=ClientType.LINUX,
            wait_response_seconds=20,
            server_tick_period=28,
            force_login=True,
            entity_desc_by_uid=description.DESC_BY_UID,
            entity_serializer_cls_by_name=eserializer.SERIAZER_BY_ECLS_NAME,
            kbenginexml=kbenginexml.root(),
        )
        client_app.set_game_layer(game_layer)

        # Запуск Event loop в отдельном треде под ClientApp
        loop = asyncio.get_event_loop()
        asyncio.set_event_loop(loop)
        thread = Thread(target=loop.run_forever, daemon=True)
        thread.start()

        future = asyncio.run_coroutine_threadsafe(client_app.start(), loop)
        while not future.done():
            time.sleep(1)
        assert future.result().success

        net_layer = ThreadedNetLayer(client_app, {}, loop, queue)

        # Мок, чтобы проверить, что ответ был в игровом треде
        game_layer.on_login = MagicMock(  # type: ignore
            side_effect=lambda *args: logger.debug("args = %s", args)
        )
        game_layer._on_call_entity_created = MagicMock(  # type: ignore
            side_effect=lambda *args: logger.debug("args = %s", args)
        )
        game_layer._on_update_entity_properties = MagicMock(  # type: ignore
            side_effect=lambda *args: logger.debug("args = %s", args)
        )
        ilayer.init(net_layer, game_layer)

        loginapp_fixture.entity_def_md5 = KBEString(settings.ENTITYDEFS_HASH)
        KBEngine.login(loginapp_fixture.account_name, loginapp_fixture.password)

        end_time = time.time() + 10
        while time.time() < end_time:
            _ = game_layer.sync_layers(1 * settings.SECOND)
            if game_layer.on_login.call_count > 0:
                break

        # Результат может быть каким угодно (в том числе и ошибка, если
        # пользователь существует). Просто проверяем, что колбэк был.
        game_layer.on_login.assert_called_once()
        # Это удачный login
        assert game_layer.on_login.call_args[0][2] is True

        # Был вызов колбэка об обновлении свойств сущности
        game_layer._on_update_entity_properties.assert_called_once()

        # Был вызов колбэка о создании сущности
        game_layer._on_call_entity_created.assert_called_once()

        client_app.stop()

        _ = loop.call_soon_threadsafe(loop.stop)
        thread.join()

    @pytest.mark.timeout(15)
    def test_createAccount(  # noqa: N802
        self,
        loginapp_fixture: LoginappMock,
    ):
        """При создании аккаунта должен прийти ответ в игровой трэд.

        Движение вызовов:
            Game -> Net -> Server -> Net -> Game

        Game и Net - в разных трэдах
        """
        queue: Queue[QueueCallbackItem] = Queue()
        game_layer = ThreadedGameLayer({}, queue)

        client_app = ClientApp(
            loginapp_addr=loginapp_fixture.tcp_addr,
            client_component_type=ComponentType.CLIENT,
            client_type=ClientType.LINUX,
            wait_response_seconds=20,
            server_tick_period=28,
            force_login=True,
            entity_desc_by_uid=description.DESC_BY_UID,
            entity_serializer_cls_by_name=eserializer.SERIAZER_BY_ECLS_NAME,
            kbenginexml=kbenginexml.root(),
        )
        client_app.set_game_layer(game_layer)

        # Запуск Event loop в отдельном треде под ClientApp
        loop = asyncio.get_event_loop()
        asyncio.set_event_loop(loop)
        thread = Thread(target=loop.run_forever, daemon=True)
        thread.start()

        future = asyncio.run_coroutine_threadsafe(client_app.start(), loop)
        while not future.done():
            time.sleep(1)
        assert future.result().success

        net_layer = ThreadedNetLayer(client_app, {}, loop, queue)

        # Мок, чтобы проверить, что ответ был в игровом треде
        game_layer.on_create_account = MagicMock(  # type: ignore
            side_effect=lambda *args: logger.debug("args = %s", args)
        )
        ilayer.init(net_layer, game_layer)

        # Имя аккаунта не должно совпадать с тем, что уже есть в Loginapp,
        # и не должно быть пустым (иначе LoginappMock вернёт ошибку).
        account_name = "".join(
            random.choices(string.ascii_letters + string.digits, k=10)
        )
        password = "".join(random.choices(string.ascii_letters + string.digits, k=10))
        KBEngine.createAccount(account_name, password)

        end_time = time.time() + 10
        while time.time() < end_time:
            _ = game_layer.sync_layers(1 * settings.SECOND)
            if game_layer.on_create_account.call_count > 0:
                break

        # Результат может быть каким угодно (в том числе и ошибка, если
        # пользователь существует). Просто проверяем, что колбэк был.
        game_layer.on_create_account.assert_called_once()

        # Это удачное создание аккаунта
        assert game_layer.on_create_account.call_args[0][0] is True

        client_app.stop()

        _ = loop.call_soon_threadsafe(loop.stop)
        thread.join()

    @pytest.mark.timeout(15)
    def test_reloginBaseapp(  # noqa: N802
        self,
        loginapp_fixture: LoginappMock,
        baseapp_fixture: BaseappMock,
    ):
        """При релогине на Baseapp должен прийти ответ в игровой трэд.

        Движение вызовов:
            Game -> Net -> Server -> Net -> Game

        Game и Net - в разных трэдах
        """
        queue: Queue[QueueCallbackItem] = Queue()
        game_layer = ThreadedGameLayer({}, queue)

        client_app = ClientApp(
            loginapp_addr=loginapp_fixture.tcp_addr,
            client_component_type=ComponentType.CLIENT,
            client_type=ClientType.LINUX,
            wait_response_seconds=20,
            server_tick_period=28,
            force_login=True,
            entity_desc_by_uid=description.DESC_BY_UID,
            entity_serializer_cls_by_name=eserializer.SERIAZER_BY_ECLS_NAME,
            kbenginexml=kbenginexml.root(),
        )
        client_app.set_game_layer(game_layer)

        # Запуск Event loop в отдельном треде под ClientApp
        loop = asyncio.get_event_loop()
        asyncio.set_event_loop(loop)
        thread = Thread(target=loop.run_forever, daemon=True)
        thread.start()

        future = asyncio.run_coroutine_threadsafe(client_app.start(), loop)
        while not future.done():
            time.sleep(1)
        assert future.result().success

        net_layer = ThreadedNetLayer(client_app, {}, loop, queue)

        # Мок, чтобы проверить, что ответ был в игровом треде
        game_layer.on_login = MagicMock(  # type: ignore
            side_effect=lambda *args: logger.debug("args = %s", args)
        )
        game_layer.on_relogin = MagicMock(  # type: ignore
            side_effect=lambda *args: logger.debug("args = %s", args)
        )
        game_layer._on_call_entity_created = MagicMock(  # type: ignore
            side_effect=lambda *args: logger.debug("args = %s", args)
        )
        game_layer._on_update_entity_properties = MagicMock(  # type: ignore
            side_effect=lambda *args: logger.debug("args = %s", args)
        )
        ilayer.init(net_layer, game_layer)

        # Сначала логин: только после него появятся данные (rnd_uuid и
        # entity_id), которые нужны для релогина
        loginapp_fixture.entity_def_md5 = KBEString(settings.ENTITYDEFS_HASH)
        KBEngine.login(loginapp_fixture.account_name, loginapp_fixture.password)

        end_time = time.time() + 10
        while time.time() < end_time:
            _ = game_layer.sync_layers(1 * settings.SECOND)
            if game_layer.on_login.call_count > 0:
                break

        game_layer.on_login.assert_called_once()
        assert game_layer.on_login.call_args[0][2] is True

        KBEngine.reloginBaseapp()

        end_time = time.time() + 10
        while time.time() < end_time:
            _ = game_layer.sync_layers(1 * settings.SECOND)
            if game_layer.on_relogin.call_count > 0:
                break

        # Колбэк о релогине был вызван в игровом трэде
        game_layer.on_relogin.assert_called_once()
        # Это удачный релогин
        assert game_layer.on_relogin.call_args[0][0] is True

        client_app.stop()

        _ = loop.call_soon_threadsafe(loop.stop)
        thread.join()

    @pytest.mark.timeout(15)
    def test_player(
        self,
        loginapp_fixture: LoginappMock,
        baseapp_fixture: BaseappMock,
    ):
        """Проверить, что возвращается плеер."""
        queue: Queue[QueueCallbackItem] = Queue()
        game_layer = ThreadedGameLayer(entities.ENTITY_CLS_BY_NAME, queue)

        client_app = ClientApp(
            loginapp_addr=loginapp_fixture.tcp_addr,
            client_component_type=ComponentType.CLIENT,
            client_type=ClientType.LINUX,
            wait_response_seconds=20,
            server_tick_period=28,
            force_login=True,
            entity_desc_by_uid=description.DESC_BY_UID,
            entity_serializer_cls_by_name=eserializer.SERIAZER_BY_ECLS_NAME,
            kbenginexml=kbenginexml.root(),
        )
        client_app.set_game_layer(game_layer)

        # Запуск Event loop в отдельном треде под ClientApp
        loop = asyncio.get_event_loop()
        asyncio.set_event_loop(loop)
        thread = Thread(target=loop.run_forever, daemon=True)
        thread.start()

        future = asyncio.run_coroutine_threadsafe(client_app.start(), loop)
        while not future.done():
            time.sleep(1)
        assert future.result().success

        net_layer = ThreadedNetLayer(client_app, {}, loop, queue)

        ilayer.init(net_layer, game_layer)

        assert KBEngine.player() is None

        loginapp_fixture.entity_def_md5 = KBEString(settings.ENTITYDEFS_HASH)
        KBEngine.login(loginapp_fixture.account_name, loginapp_fixture.password)

        end_time = time.time() + 10
        while time.time() < end_time:
            _ = game_layer.sync_layers(1 * settings.SECOND)
            if KBEngine.player() is not None:
                break

        # После логина стало не нулевое значение
        assert KBEngine.player() is not None

        client_app.stop()

        _ = loop.call_soon_threadsafe(loop.stop)
        thread.join()

        account = KBEngine.player()
        assert account is not None
        assert account.className == "Account"

        assert account is game_layer.get_game_state().get_player()

    @pytest.mark.timeout(15)
    def test_resetPassword(  # noqa: N802
        self,
        loginapp_fixture: LoginappMock,
    ):
        """При запросе сброса пароля должен прийти ответ в игровой трэд.

        Движение вызовов:
            Game -> Net -> Server -> Net -> Game

        Game и Net - в разных трэдах
        """
        queue: Queue[QueueCallbackItem] = Queue()
        game_layer = ThreadedGameLayer({}, queue)

        client_app = ClientApp(
            loginapp_addr=loginapp_fixture.tcp_addr,
            client_component_type=ComponentType.CLIENT,
            client_type=ClientType.LINUX,
            wait_response_seconds=20,
            server_tick_period=28,
            force_login=True,
            entity_desc_by_uid=description.DESC_BY_UID,
            entity_serializer_cls_by_name=eserializer.SERIAZER_BY_ECLS_NAME,
            kbenginexml=kbenginexml.root(),
        )
        client_app.set_game_layer(game_layer)

        # Запуск Event loop в отдельном треде под ClientApp
        loop = asyncio.get_event_loop()
        asyncio.set_event_loop(loop)
        thread = Thread(target=loop.run_forever, daemon=True)
        thread.start()

        future = asyncio.run_coroutine_threadsafe(client_app.start(), loop)
        while not future.done():
            time.sleep(1)
        assert future.result().success

        net_layer = ThreadedNetLayer(client_app, {}, loop, queue)

        # Мок, чтобы проверить, что ответ был в игровом треде
        game_layer.on_reset_password = MagicMock(  # type: ignore
            side_effect=lambda *args: logger.debug("args = %s", args)
        )
        ilayer.init(net_layer, game_layer)

        # Аккаунт не важен для мока: LoginappMock отвечает SUCCESS
        # на любой запрос сброса пароля (он только strip-ит имя).
        account_name = "".join(
            random.choices(string.ascii_letters + string.digits, k=10)  # noqa: S311
        )
        KBEngine.resetPassword(account_name)

        end_time = time.time() + 10
        while time.time() < end_time:
            _ = game_layer.sync_layers(1 * settings.SECOND)
            if game_layer.on_reset_password.call_count > 0:
                break

        # Результат может быть каким угодно (в том числе и ошибка, если
        # пользователь существует). Просто проверяем, что колбэк был.
        game_layer.on_reset_password.assert_called_once()

        # Это удачный запрос сброса пароля
        assert game_layer.on_reset_password.call_args[0][0] is True

        client_app.stop()

        _ = loop.call_soon_threadsafe(loop.stop)
        thread.join()

    @pytest.mark.timeout(15)
    def test_findEntity(
        self,
        loginapp_fixture: LoginappMock,
        baseapp_fixture: BaseappMock,
    ):
        """Проверить поиск сущности."""
        queue: Queue[QueueCallbackItem] = Queue()
        game_layer = ThreadedGameLayer(entities.ENTITY_CLS_BY_NAME, queue)

        client_app = ClientApp(
            loginapp_addr=loginapp_fixture.tcp_addr,
            client_component_type=ComponentType.CLIENT,
            client_type=ClientType.LINUX,
            wait_response_seconds=20,
            server_tick_period=28,
            force_login=True,
            entity_desc_by_uid=description.DESC_BY_UID,
            entity_serializer_cls_by_name=eserializer.SERIAZER_BY_ECLS_NAME,
            kbenginexml=kbenginexml.root(),
        )
        client_app.set_game_layer(game_layer)

        # Запуск Event loop в отдельном треде под ClientApp
        loop = asyncio.get_event_loop()
        asyncio.set_event_loop(loop)
        thread = Thread(target=loop.run_forever, daemon=True)
        thread.start()

        future = asyncio.run_coroutine_threadsafe(client_app.start(), loop)
        while not future.done():
            time.sleep(1)
        assert future.result().success

        net_layer = ThreadedNetLayer(client_app, {}, loop, queue)

        ilayer.init(net_layer, game_layer)

        assert len(KBEngine.entities) == 0

        loginapp_fixture.entity_def_md5 = KBEString(settings.ENTITYDEFS_HASH)
        KBEngine.login(loginapp_fixture.account_name, loginapp_fixture.password)

        end_time = time.time() + 10
        while time.time() < end_time:
            _ = game_layer.sync_layers(1 * settings.SECOND)
            if KBEngine.player() is not None:
                break

        client_app.stop()

        _ = loop.call_soon_threadsafe(loop.stop)
        thread.join()

        account = KBEngine.player()
        assert account is not None
        assert KBEngine.entities[account.id] is account
        assert KBEngine.findEntity(account.id) is account

    @pytest.mark.timeout(15)
    def test_bindAccountEmail(  # noqa: N802
        self,
        loginapp_fixture: LoginappMock,
        baseapp_fixture: BaseappMock,
    ):
        """При привязке email ответ должен прийти в игровой трэд.

        Движение вызовов:
            Game -> Net -> Server -> Net -> Game

        Game и Net - в разных трэдах
        """
        queue: Queue[QueueCallbackItem] = Queue()
        game_layer = ThreadedGameLayer(entities.ENTITY_CLS_BY_NAME, queue)

        client_app = ClientApp(
            loginapp_addr=loginapp_fixture.tcp_addr,
            client_component_type=ComponentType.CLIENT,
            client_type=ClientType.LINUX,
            wait_response_seconds=20,
            server_tick_period=28,
            force_login=True,
            entity_desc_by_uid=description.DESC_BY_UID,
            entity_serializer_cls_by_name=eserializer.SERIAZER_BY_ECLS_NAME,
            kbenginexml=kbenginexml.root(),
        )
        client_app.set_game_layer(game_layer)

        # Запуск Event loop в отдельном треде под ClientApp
        loop = asyncio.get_event_loop()
        asyncio.set_event_loop(loop)
        thread = Thread(target=loop.run_forever, daemon=True)
        thread.start()

        future = asyncio.run_coroutine_threadsafe(client_app.start(), loop)
        while not future.done():
            time.sleep(1)
        assert future.result().success

        net_layer = ThreadedNetLayer(client_app, {}, loop, queue)

        ilayer.init(net_layer, game_layer)

        game_layer.on_bind_account_email = MagicMock(  # type: ignore
            side_effect=lambda *args: logger.debug("args = %s", args)
        )

        # Сначала логин: только после него появляются данные (пароль для
        # KBEngine.bindAccountEmail и entity_id на стороне Baseapp)
        loginapp_fixture.entity_def_md5 = KBEString(settings.ENTITYDEFS_HASH)
        KBEngine.login(loginapp_fixture.account_name, loginapp_fixture.password)

        end_time = time.time() + 10
        while time.time() < end_time:
            _ = game_layer.sync_layers(1 * settings.SECOND)
            if game_layer.get_game_state().get_account_name() != "":
                break

        assert game_layer.get_game_state().get_account_name() != ""

        # Пароль должен быть сохранён в состоянии, иначе bindAccountEmail
        # отправит пустой пароль (а assert player() != None всё равно пройдёт)
        assert game_layer.get_game_state().get_password().strip()

        email = (
            "".join(
                random.choices(string.ascii_letters + string.digits, k=10)  # noqa: S311
            )
            + "@example.com"
        )
        KBEngine.bindAccountEmail(email)

        end_time = time.time() + 10
        while time.time() < end_time:
            _ = game_layer.sync_layers(1 * settings.SECOND)
            if game_layer.on_bind_account_email.call_count > 0:
                break

        # Колбэк о привязке email был вызван в игровом трэде
        game_layer.on_bind_account_email.assert_called_once()
        # Это удачная привязка email (BaseappMock отвечает SUCCESS)
        assert game_layer.on_bind_account_email.call_args[0][0] is True

        client_app.stop()

        _ = loop.call_soon_threadsafe(loop.stop)
        thread.join()

    @pytest.mark.timeout(15)
    def test_bindAccountEmail_without_login(  # noqa: N802
        self,
        loginapp_fixture: LoginappMock,
        baseapp_fixture: BaseappMock,
    ):
        """Без логина KBEngine.bindAccountEmail падает на assert (как в API)."""
        queue: Queue[QueueCallbackItem] = Queue()
        game_layer = ThreadedGameLayer({}, queue)

        client_app = ClientApp(
            loginapp_addr=loginapp_fixture.tcp_addr,
            client_component_type=ComponentType.CLIENT,
            client_type=ClientType.LINUX,
            wait_response_seconds=20,
            server_tick_period=28,
            force_login=True,
            entity_desc_by_uid=description.DESC_BY_UID,
            entity_serializer_cls_by_name=eserializer.SERIAZER_BY_ECLS_NAME,
            kbenginexml=kbenginexml.root(),
        )
        client_app.set_game_layer(game_layer)

        loop = asyncio.get_event_loop()
        asyncio.set_event_loop(loop)
        thread = Thread(target=loop.run_forever, daemon=True)
        thread.start()

        future = asyncio.run_coroutine_threadsafe(client_app.start(), loop)
        while not future.done():
            time.sleep(1)
        assert future.result().success

        net_layer = ThreadedNetLayer(client_app, {}, loop, queue)

        game_layer.on_bind_account_email = MagicMock(  # type: ignore
            side_effect=lambda *args: logger.debug("args = %s", args)
        )

        ilayer.init(net_layer, game_layer)

        assert KBEngine.player() is None

        KBEngine.bindAccountEmail("user@example.com")

        end_time = time.time() + 10
        while time.time() < end_time:
            _ = game_layer.sync_layers(1 * settings.SECOND)
            if game_layer.on_bind_account_email.call_count > 0:
                break

        # Колбэк о привязке email был вызван в игровом трэде
        game_layer.on_bind_account_email.assert_called_once()
        # Неудачная привязка email
        assert game_layer.on_bind_account_email.call_args[0][0] is False

        client_app.stop()

        _ = loop.call_soon_threadsafe(loop.stop)
        thread.join()

    @pytest.mark.skipif(
        not is_real_kbengine_loginapp() and not is_real_kbengine_baseapp(),
        reason="Only for real Baseapp and Loginapp",
    )
    @pytest.mark.timeout(15)
    def test_setNewPassword(  # noqa: N802
        self,
        loginapp_fixture: LoginappMock,
        baseapp_fixture: BaseappMock,
    ):
        """При смене пароля ответ должен прийти в игровой трэд.

        Смена пароля идёт на новом аккаунте, чтобы не испортить старые данные.
        Но мок бэйзапа не хранит созданные аккаунты, поэтому или не залогиниться
        или изменить пароль у существующего аккаунта (а это сломает серверные
        реальные тесты). Поэтому только на живом.

        Движение вызовов:
            Game -> Net -> Server -> Net -> Game

        Game и Net - в разных трэдах
        """
        queue: Queue[QueueCallbackItem] = Queue()
        game_layer = ThreadedGameLayer(entities.ENTITY_CLS_BY_NAME, queue)

        client_app = ClientApp(
            loginapp_addr=loginapp_fixture.tcp_addr,
            client_component_type=ComponentType.CLIENT,
            client_type=ClientType.LINUX,
            wait_response_seconds=20,
            server_tick_period=28,
            force_login=True,
            entity_desc_by_uid=description.DESC_BY_UID,
            entity_serializer_cls_by_name=eserializer.SERIAZER_BY_ECLS_NAME,
            kbenginexml=kbenginexml.root(),
        )
        client_app.set_game_layer(game_layer)

        # Запуск Event loop в отдельном треде под ClientApp
        loop = asyncio.get_event_loop()
        asyncio.set_event_loop(loop)
        thread = Thread(target=loop.run_forever, daemon=True)
        thread.start()

        future = asyncio.run_coroutine_threadsafe(client_app.start(), loop)
        while not future.done():
            time.sleep(1)
        assert future.result().success

        net_layer = ThreadedNetLayer(client_app, {}, loop, queue)

        ilayer.init(net_layer, game_layer)

        game_layer.on_set_new_password = MagicMock(  # type: ignore
            side_effect=lambda *args: logger.debug("args = %s", args)
        )

        # Сначала логин: только после него появляются данные (entity_id на
        # стороне Baseapp) и сохраняется пароль, нужные для KBEngine.newPassword
        account_name = "".join(
            random.choices(string.ascii_letters + string.digits, k=10)
        )
        password = "".join(random.choices(string.ascii_letters + string.digits, k=10))
        loginapp_fixture.entity_def_md5 = KBEString(settings.ENTITYDEFS_HASH)
        KBEngine.login(account_name, password)

        end_time = time.time() + 10
        while time.time() < end_time:
            _ = game_layer.sync_layers(1 * settings.SECOND)
            if game_layer.get_game_state().get_account_name() != "":
                break

        assert game_layer.get_game_state().get_account_name() != ""

        # Старый пароль берём из состояния (он сохранён после логина) —
        # на настоящем сервере проверяется совпадение старого пароля
        oldpassword = game_layer.get_game_state().get_password()
        assert oldpassword.strip()

        newpassword = "".join(
            random.choices(string.ascii_letters + string.digits, k=10)  # noqa: S311
        )
        KBEngine.newPassword(oldpassword, newpassword)

        end_time = time.time() + 10
        while time.time() < end_time:
            _ = game_layer.sync_layers(1 * settings.SECOND)
            if game_layer.on_set_new_password.call_count > 0:
                break

        # Колбэк о смене пароля был вызван в игровом трэде
        game_layer.on_set_new_password.assert_called_once()
        # Это удачная смена пароля (BaseappMock отвечает SUCCESS)
        assert game_layer.on_set_new_password.call_args[0][0] is True

        client_app.stop()

        _ = loop.call_soon_threadsafe(loop.stop)
        thread.join()

    @pytest.mark.timeout(15)
    def test_setNewPassword_without_login(  # noqa: N802
        self,
        loginapp_fixture: LoginappMock,
        baseapp_fixture: BaseappMock,
    ):
        """Без логина KBEngine.newPassword падает на assert (как в API)."""
        queue: Queue[QueueCallbackItem] = Queue()
        game_layer = ThreadedGameLayer({}, queue)

        client_app = ClientApp(
            loginapp_addr=loginapp_fixture.tcp_addr,
            client_component_type=ComponentType.CLIENT,
            client_type=ClientType.LINUX,
            wait_response_seconds=20,
            server_tick_period=28,
            force_login=True,
            entity_desc_by_uid=description.DESC_BY_UID,
            entity_serializer_cls_by_name=eserializer.SERIAZER_BY_ECLS_NAME,
            kbenginexml=kbenginexml.root(),
        )
        client_app.set_game_layer(game_layer)

        loop = asyncio.get_event_loop()
        asyncio.set_event_loop(loop)
        thread = Thread(target=loop.run_forever, daemon=True)
        thread.start()

        future = asyncio.run_coroutine_threadsafe(client_app.start(), loop)
        while not future.done():
            time.sleep(1)
        assert future.result().success

        net_layer = ThreadedNetLayer(client_app, {}, loop, queue)

        game_layer.on_set_new_password = MagicMock(  # type: ignore
            side_effect=lambda *args: logger.debug("args = %s", args)
        )

        ilayer.init(net_layer, game_layer)

        assert KBEngine.player() is None

        oldpassword = game_layer.get_game_state().get_password()
        assert not oldpassword.strip()

        newpassword = "".join(
            random.choices(string.ascii_letters + string.digits, k=10)  # noqa: S311
        )
        # Без логина KBEngine.newPassword должен упасть на assert
        KBEngine.newPassword(oldpassword, newpassword)

        end_time = time.time() + 10
        while time.time() < end_time:
            _ = game_layer.sync_layers(1 * settings.SECOND)
            if game_layer.on_set_new_password.call_count > 0:
                break

        # Колбэк о смене пароля был вызван в игровом трэде
        game_layer.on_set_new_password.assert_called_once()
        # Это удачная смена пароля (BaseappMock отвечает SUCCESS)
        assert game_layer.on_set_new_password.call_args[0][0] is False

        client_app.stop()

        _ = loop.call_soon_threadsafe(loop.stop)
        thread.join()
