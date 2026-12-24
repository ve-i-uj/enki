"""Tests for Client entity message handlers."""

import unittest
from typing import TYPE_CHECKING
from unittest.mock import create_autospec

import pytest

from enki import msgspec
from enki.apps.clientapp.iclientapp import IGameLayer
from enki.apps.clientapp.netlayer import ClientApp
from enki.kbeenum import ClientType, ComponentType
from enki.msg.msg_serializer import MessageSerializer
from enki.msg_parser.client_msg_parser import (
    DelSpaceDataMsgParser,
    InitSpaceDataMsgParser,
    OnStreamDataCompletedMsgParser,
    OnStreamDataRecvMsgParser,
    OnStreamDataStartedMsgParser,
    SetSpaceDataMsgParser,
    StreamTypeEnum,
)
from enki.net import client
from enki.net.addr import Addr, Port
from tests.data.descr import description, eserializer, kbenginexml

if TYPE_CHECKING:
    from enki.msg_parser.imsg_parser import MsgParserResult


class TestOnEntityDestroyedClientAppHandler:
    """Test Client::onEntityDestroyed в обработчике приложения."""

    # TODO(burov_alexey@mail.ru): [2026-12-24 19:01]:
    # Здесь аватара сущность. Только последовательность, как у обычной сущности.
    # Но можно поменять, когда буду смотреть реальные данные в кокосе.
    def test_entity(self) -> None:
        """Тест уничтожения обычной не proxy сущности."""
        serializer = MessageSerializer(msgspec.ClientMsgSpecByID)

        # Сперва нужно сущность создать потом только уничтожить
        #
        # entity_id - 2142
        #
        data_1 = b"\xff\x01\xb7\x00^\x08\x00\x00\x00\x03\x01\x00\x00\x00\x00\x01\x81\xe5@D\x83\x00SC3#BD\x00\x02\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x04\x00\x00\x00\x00\x00\x05\x00\x00\x00\x00\x00\x06\x00\x00\x00\x00\x00\x07\x00\x00\x00\x00\x00\x08\x07\x00\x00\x00i\x08\x00\x00\x03\x00\x02\x00\x08\x04\xe9\x03\x00\x00\x08\x05\xc8\x01\x00\x00\x00\n\x07\x00\x00\x00i\x08\x00\x00\x04\x00\x02\x00\n\x04\xe9\x03\x00\x00\n\x05x\x03\x00\x00\x00\x0b\x00\x00\x00\x00\x00\x0c\x01\x00\x00\r\x81J]\x05\x00\x0e\x01\x00\x0f<\x00\x10\r\x00\x00\x00test_bot_2151\x00\x11\x00\x00\x00\x12\x01\x00\x00\x00\x00\x13\x00\x00\x14\x00\x00\x15\x00\x00\x00\x00\x00\x16\x00\x00\x00\x00"
        onUpdatePropertys_msg, _data_tail = serializer.deserialize(memoryview(data_1))
        assert onUpdatePropertys_msg is not None

        data_2 = b"\xfb\x01\x06\x00^\x08\x00\x00\x02\x00"
        onEntityEnterWorld_msg, _data_tail = serializer.deserialize(memoryview(data_2))
        assert onEntityEnterWorld_msg is not None

        data_3 = b"\x00\x02^\x08\x00\x00"
        onEntityDestroyed_msg, _data_tail = serializer.deserialize(memoryview(data_3))
        assert onEntityDestroyed_msg is not None

        # ClientApp здесь используется, как связующее звено с игровым слоем
        # и хранилище сообщений Client::onUpdatePropertys, пришедших раньше,
        # чем сообщение о создании сущности.
        #
        # Адрес Loginapp может быть любой, т.к. клиент не будет запускаться.
        #
        client_app = ClientApp(
            loginapp_addr=Addr("0.0.0.0", Port.get_no_port_obj()),  # noqa: S104
            client_component_type=ComponentType.CLIENT,
            client_type=ClientType.LINUX,
            wait_response_seconds=5,
            server_tick_period=0.1,
            entity_desc_by_uid=description.DESC_BY_UID,
            entity_rpc_serializer=eserializer.SERIAZER_BY_ECLS_NAME,
            kbenginexml=kbenginexml.root(),
        )

        # Мок нужен, чтобы отследить были ли вызовы в игровой слой.
        game_layer: IGameLayer = create_autospec(  # pyright: ignore[reportAny]
            IGameLayer, instance=True
        )
        client_app.set_game_layer(game_layer)

        client_app.on_receive_msg(onUpdatePropertys_msg)
        client_app.on_receive_msg(onEntityEnterWorld_msg)
        client_app.on_receive_msg(onEntityDestroyed_msg)

        # Проверяем колбэки в игровой слой
        entity_id = 2142
        # Сущность уничтожена. Колбэк для слоя и для пользователя.
        game_layer.call_entity_destroyed.assert_called_with(entity_id)
        game_layer.call_entity_method.assert_called_with(entity_id, "onDestroy", ())

        # Уведомляются компоненты
        game_layer.call_component_method.assert_any_call(
            entity_id, "component1", "onDetached", ()
        )
        game_layer.call_component_method.assert_any_call(
            entity_id, "component2", "onDetached", ()
        )
        game_layer.call_component_method.assert_any_call(
            entity_id, "component3", "onDetached", ()
        )


class TestOnEntityEnterSpaceClientAppHandler:
    """Test Client::onEntityEnterSpace в обработчике приложения."""

    def test_entity(self) -> None:
        """Тест входа обычной не proxy сущности в пространство."""
        serializer = MessageSerializer(msgspec.ClientMsgSpecByID)

        # Сперва нужно сущность создать, потом только отправить в пространство.
        #
        # entity_id - 2142
        #
        data_1 = b"\xff\x01\xb7\x00^\x08\x00\x00\x00\x03\x01\x00\x00\x00\x00\x01\x81\xe5@D\x83\x00SC3#BD\x00\x02\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x04\x00\x00\x00\x00\x00\x05\x00\x00\x00\x00\x00\x06\x00\x00\x00\x00\x00\x07\x00\x00\x00\x00\x00\x08\x07\x00\x00\x00i\x08\x00\x00\x03\x00\x02\x00\x08\x04\xe9\x03\x00\x00\x08\x05\xc8\x01\x00\x00\x00\n\x07\x00\x00\x00i\x08\x00\x00\x04\x00\x02\x00\n\x04\xe9\x03\x00\x00\n\x05x\x03\x00\x00\x00\x0b\x00\x00\x00\x00\x00\x0c\x01\x00\x00\r\x81J]\x05\x00\x0e\x01\x00\x0f<\x00\x10\r\x00\x00\x00test_bot_2151\x00\x11\x00\x00\x00\x12\x01\x00\x00\x00\x00\x13\x00\x00\x14\x00\x00\x15\x00\x00\x00\x00\x00\x16\x00\x00\x00\x00"
        onUpdatePropertys_msg, _data_tail = serializer.deserialize(memoryview(data_1))
        assert onUpdatePropertys_msg is not None

        # Client::onCreatedProxies: entity_id = 2142, entityType = "Avatar"
        data_0 = (
            b"\xf8\x01"  # msg_id = 504
            b"\x13\x00"  # length = 19
            b"\x00\x00\x07\x00\xf9\x38\xfe\x62"  # rndUUID (UINT64)
            b"\x5e\x08\x00\x00"  # eid = 2142 (ENTITY_ID)
            b"Avatar\x00"  # entityType (STRING)
        )
        onCreatedProxies_msg, _data_tail = serializer.deserialize(memoryview(data_0))
        assert onCreatedProxies_msg is not None

        # onEntityEnterSpace: entity_id = 2142, space_id = 1,
        # is_on_ground = False (0x00)
        data_3 = b"\xfd\x01\t\x00^\x08\x00\x00\x01\x00\x00\x00\x00"
        onEntityEnterSpace_msg, _data_tail = serializer.deserialize(memoryview(data_3))
        assert onEntityEnterSpace_msg is not None

        # ClientApp здесь используется, как связующее звено с игровым слоем
        # и хранилище сообщений Client::onUpdatePropertys, пришедших раньше,
        # чем сообщение о создании сущности.
        #
        # Адрес Loginapp может быть любой, т.к. клиент не будет запускаться.
        #
        client_app = ClientApp(
            loginapp_addr=Addr("0.0.0.0", Port.get_no_port_obj()),  # noqa: S104
            client_component_type=ComponentType.CLIENT,
            client_type=ClientType.LINUX,
            wait_response_seconds=5,
            server_tick_period=0.1,
            entity_desc_by_uid=description.DESC_BY_UID,
            entity_rpc_serializer=eserializer.SERIAZER_BY_ECLS_NAME,
            kbenginexml=kbenginexml.root(),
        )

        # Мок нужен, чтобы отследить были ли вызовы в игровой слой.
        game_layer: IGameLayer = create_autospec(  # pyright: ignore[reportAny]
            IGameLayer, instance=True
        )
        client_app.set_game_layer(game_layer)

        client_app.on_receive_msg(onUpdatePropertys_msg)
        client_app.on_receive_msg(onCreatedProxies_msg)
        client_app.on_receive_msg(onEntityEnterSpace_msg)

        # Проверяем колбэки в игровой слой
        entity_id = 2142

        # Свойства сущности обновлены: spaceID и onGround
        game_layer.call_update_space_id(1)
        game_layer.call_update_entity_properties.assert_called_with(
            entity_id,
            {
                "_onGround": False,
            },
        )

        # Уведомляется игровой слой
        game_layer.call_entity_method.assert_called_with(entity_id, "onEnterSpace", ())

        # Уведомляются компоненты
        game_layer.call_component_method.assert_any_call(
            entity_id, "component1", "onEnterSpace", ()
        )
        game_layer.call_component_method.assert_any_call(
            entity_id, "component2", "onEnterSpace", ()
        )
        game_layer.call_component_method.assert_any_call(
            entity_id, "component3", "onEnterSpace", ()
        )


class TestOnEntityEnterWorldClientAppHandler:
    """Test Client::onEntityEnterWorld в обработчике приложения."""

    # Общие данные: entity_id = 2142, entity_type_id = 2 ("Avatar"),
    # у сущности три компонента: component1, component2, component3.

    # Client::onUpdatePropertys для entity_id = 2142
    _DATA_ON_UPDATE_PROPERTYS = (
        b"\xff\x01\xb7\x00^\x08\x00\x00\x00\x03\x01\x00\x00\x00\x00\x01"
        b"\x81\xe5@D\x83\x00SC3#BD\x00\x02\x00\x00\x00\x00\x00\x00\x00\x00"
        b"\x00\x00\x00\x00\x00\x04\x00\x00\x00\x00\x00\x05\x00\x00\x00\x00"
        b"\x00\x06\x00\x00\x00\x00\x00\x07\x00\x00\x00\x00\x00\x08\x07\x00"
        b"\x00\x00i\x08\x00\x00\x03\x00\x02\x00\x08\x04\xe9\x03\x00\x00\x08"
        b"\x05\xc8\x01\x00\x00\x00\n\x07\x00\x00\x00i\x08\x00\x00\x04\x00"
        b"\x02\x00\n\x04\xe9\x03\x00\x00\n\x05x\x03\x00\x00\x00\x0b\x00\x00"
        b"\x00\x00\x00\x0c\x01\x00\x00\r\x81J]\x05\x00\x0e\x01\x00\x0f<\x00"
        b"\x10\r\x00\x00\x00test_bot_2151\x00\x11\x00\x00\x00\x12\x01\x00\x00"
        b"\x00\x00\x13\x00\x00\x14\x00\x00\x15\x00\x00\x00\x00\x00\x16\x00"
        b"\x00\x00\x00"
    )

    def _make_client_app(self) -> ClientApp:
        return ClientApp(
            loginapp_addr=Addr("0.0.0.0", Port.get_no_port_obj()),  # noqa: S104
            client_component_type=ComponentType.CLIENT,
            client_type=ClientType.LINUX,
            wait_response_seconds=5,
            server_tick_period=0.1,
            entity_desc_by_uid=description.DESC_BY_UID,
            entity_rpc_serializer=eserializer.SERIAZER_BY_ECLS_NAME,
            kbenginexml=kbenginexml.root(),
        )

    def _assert_enter_world_callbacks(
        self, game_layer: IGameLayer, entity_id: int, desc_name: str
    ) -> None:
        # Сущность создана
        game_layer.call_entity_created.assert_called_once_with(entity_id, desc_name)

        # Компоненты присоединены
        for comp_name in ("component1", "component2", "component3"):
            game_layer.call_component_onAttached.assert_any_call(entity_id, comp_name)

        # Колбэк входа в мир для сущности
        game_layer.call_entity_method.assert_called_with(entity_id, "onEnterWorld", ())

        # Колбэк входа в мир для компонентов
        for comp_name in ("component1", "component2", "component3"):
            game_layer.call_component_method.assert_any_call(
                entity_id, comp_name, "onEnterWorld", ()
            )

        # Обновлено свойство onGround
        game_layer.call_update_entity_properties.assert_any_call(
            entity_id, {"_onGround": 0}
        )

    def test_entity_type_is_uint8(self) -> None:
        """Тест: entity_type_id кодируется как UINT16 (is_entitydefAliasID=False)."""
        serializer = MessageSerializer(msgspec.ClientMsgSpecByID)

        onUpdatePropertys_msg, _ = serializer.deserialize(
            memoryview(self._DATA_ON_UPDATE_PROPERTYS)
        )
        assert onUpdatePropertys_msg is not None

        # Client::onEntityEnterWorld: entity_id = 2142, entity_type_id = 2
        # payload = 4 (eid) + 2 (type) = 6 -> \x06\x00
        data = b"\xfb\x01\x06\x00^\x08\x00\x00\x02\x00"
        onEntityEnterWorld_msg, _ = serializer.deserialize(memoryview(data))
        assert onEntityEnterWorld_msg is not None

        client_app = self._make_client_app()
        game_layer: IGameLayer = create_autospec(  # pyright: ignore[reportAny]
            IGameLayer, instance=True
        )
        client_app.set_game_layer(game_layer)

        # Убедимся, что используется UINT8-ветка
        assert client_app._entity_helper.is_entitydefAliasID is True

        client_app.on_receive_msg(onUpdatePropertys_msg)
        client_app.on_receive_msg(onEntityEnterWorld_msg)

        entity_id = 2142
        desc = client_app._entity_helper.get_entity_descr_by_uid(2)
        self._assert_enter_world_callbacks(game_layer, entity_id, desc.name)

    def test_entity_type_is_uint16(self, monkeypatch) -> None:
        """Тест: entity_type_id кодируется как UINT8 (is_entitydefAliasID=True)."""
        serializer = MessageSerializer(msgspec.ClientMsgSpecByID)

        onUpdatePropertys_msg, _ = serializer.deserialize(
            memoryview(self._DATA_ON_UPDATE_PROPERTYS)
        )
        assert onUpdatePropertys_msg is not None

        # Client::onEntityEnterWorld: entity_id = 2142, entity_type_id = 2
        data = b"\xfb\x01\x06\x00^\x08\x00\x00\x02\x00"
        onEntityEnterWorld_msg, _ = serializer.deserialize(memoryview(data))
        assert onEntityEnterWorld_msg is not None

        client_app = self._make_client_app()
        game_layer: IGameLayer = create_autospec(  # pyright: ignore[reportAny]
            IGameLayer, instance=True
        )
        client_app.set_game_layer(game_layer)

        # Принудительно включаем UINT16-ветку
        monkeypatch.setattr(
            type(client_app._entity_helper),
            "is_entitydefAliasID",
            property(lambda self: False),
        )
        assert client_app._entity_helper.is_entitydefAliasID is False

        client_app.on_receive_msg(onUpdatePropertys_msg)
        client_app.on_receive_msg(onEntityEnterWorld_msg)

        entity_id = 2142
        desc = client_app._entity_helper.get_entity_descr_by_uid(2)
        self._assert_enter_world_callbacks(game_layer, entity_id, desc.name)
