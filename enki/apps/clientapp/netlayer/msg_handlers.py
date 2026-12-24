"""Обработчики сообщений от сервера KBEngine."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any, override

from enki import msgspec
from enki.apps.clientapp.netlayer.entity_sub_system.entity_msg_parsers import (
    OnEntityDestroyedEntityMsgParser,
    OnEntityEnterSpaceEntityMsgParser,
    OnEntityLeaveWorldEntityMsgParser,
    OnEntityLeaveWorldOptimizedEntityMsgParser,
    OnSetEntityPosAndDirEntityMsgParser,
)
from enki.kbetype.decoders.custom_decoders import ENTITY_ID
from enki.misc import devonly
from enki.msg_parser.client_msg_parser import InitSpaceDataMsgParser

from .entity_sub_system import (
    OnCreatedProxiesEntityMsgParser,
    OnEntityEnterWorldEntityMsgParser,
    OnRemoteMethodCallEntityMsgParser,
    OnUpdatePropertysEntityMsgParser,
)

if TYPE_CHECKING:
    from enki.apps.clientapp.netlayer.entity_sub_system import EntityHelper
    from enki.msg.message import Message

    from .clientapp import ClientApp


logger = logging.getLogger(__name__)

__all__ = [
    "Handler",
    "OnCreatedProxiesClientAppHandler",
    "OnEntityEnterWorldClientAppHandler",
    "OnRemoteMethodCallClientAppHandler",
    "OnUpdatePropertysClientAppHandler",
]


class Handler:
    """Базовый обработчик сообщения от сервера KBEngine."""

    def handle(self, msg: Message) -> None:  # pyright: ignore[reportUnusedParameter]
        """Обработать сообщение.

        :param msg: Сообщение от сервера KBEngine.
        """

    @override
    def __str__(self) -> str:
        return f"{self.__class__.__name__}()"

    __repr__ = __str__  # pyright: ignore[reportUnannotatedClassAttribute]


class _ClientAppHandler(Handler):
    """Базовый обработчик сообщения, привязанный к клиентскому приложению."""

    def __init__(self, entity_helper: EntityHelper, app: ClientApp) -> None:
        """Инициализировать обработчик.

        :param entity_helper: Помощник для работы с описаниями сущностей.
        :param app: Клиентское приложение.
        """
        super().__init__()

        self._clientapp: ClientApp = app
        # В этом атрибуте хранится изменяющееся кол-во сущностей для оптимизации
        # при парсинге entity-сообщений (это нужно, чтобы поддержать протокол
        # KBEngine v2.x)
        self._entity_helper: EntityHelper = entity_helper


class OnUpdatePropertysClientAppHandler(_ClientAppHandler):
    """Обработчик сообщения об обновлении свойств сущности."""

    @override
    def handle(self, msg: Message) -> None:
        """Обработать сообщение об обновлении свойств.

        Обновляет свойства компонентов и самой сущности в игровом мире.

        :param msg: Сообщение onUpdatePropertys.
        """
        logger.debug("%s: %s", self, devonly.func_args_values())

        values: tuple[Any, ...] = msg.get_values()
        data = memoryview(values[0])
        entity_id, _offset = ENTITY_ID.decode(data)

        cls_name = self._entity_helper.get_entity_cls_name_by_eid(entity_id)
        if cls_name is None:
            self._clientapp.add_pending_msg(entity_id, msg)
            return

        res = OnUpdatePropertysEntityMsgParser(self._entity_helper).parse(msg)
        assert res.result is not None

        pd = res.result
        entity_id = pd.entity_id

        for prop_name, ec_property_data in pd.ec_properties.items():
            self._clientapp.get_game_layer().call_update_component_properties(
                entity_id, prop_name, ec_property_data  # pyright: ignore[reportAny]
            )

        self._clientapp.get_game_layer().call_update_entity_properties(
            entity_id, pd.e_properties
        )


class OnCreatedProxiesClientAppHandler(_ClientAppHandler):
    """Обработчик сообщения о создании прокси-сущности (игрока)."""

    @override
    def handle(self, msg: Message) -> None:
        """Обработать сообщение о создании прокси-сущности.

        Регистрирует player-сущность, создаёт её в игровом мире и
        присоединяет к ней все компоненты.

        :param msg: Сообщение onCreatedProxies.
        """
        logger.debug("%s: %s", self, devonly.func_args_values())

        res = OnCreatedProxiesEntityMsgParser(self._entity_helper).parse(msg)
        assert res.success
        assert res.result is not None

        pd = res.result

        self._entity_helper.on_entity_created(pd.entity_id, pd.cls_name, is_player=True)

        desc = self._entity_helper.get_entity_descr_by_cls_name(pd.cls_name)
        self._clientapp.get_game_layer().call_entity_created(
            pd.entity_id, entity_cls_name=pd.cls_name, session_key=pd.rnd_uuid
        )
        for comp_name in desc.component_names:
            self._clientapp.get_game_layer().call_component_onAttached(
                pd.entity_id, comp_name
            )

        self._clientapp.resend_pending_msgs(pd.entity_id)


class OnEntityEnterWorldClientAppHandler(_ClientAppHandler):
    """Обработчик сообщения о входе сущности в мир."""

    @override
    def handle(self, msg: Message) -> None:
        """Обработать сообщение о входе сущности в мир.

        Создаёт сущность в игровом мире (если это не игрок), присоединяет
        её компоненты, вызывает методы ``onEnterWorld`` и обновляет
        свойство ``onGround``.

        :param msg: Сообщение onEntityEnterWorld.
        """
        logger.debug("%s: %s", self, devonly.func_args_values())
        res = OnEntityEnterWorldEntityMsgParser(self._entity_helper).parse(msg)
        assert res.success
        assert res.result is not None

        pd = res.result
        entity_id = pd.entity_id

        desc = self._entity_helper.get_entity_descr_by_uid(pd.entity_type_id)

        # Инициализация сущности и компонентов сущности
        self._clientapp.get_game_layer().call_entity_created(entity_id, desc.name)
        for comp_name in desc.component_names:
            self._clientapp.get_game_layer().call_component_onAttached(
                entity_id, comp_name
            )

        self._entity_helper.on_entity_created(pd.entity_id, desc.name, is_player=False)

        # И теперь колбэк входа в мир
        self._clientapp.get_game_layer().call_entity_method(
            entity_id, "onEnterWorld", ()
        )
        for comp_name in desc.component_names:
            self._clientapp.get_game_layer().call_component_method(
                entity_id, comp_name, "onEnterWorld", ()
            )

        self._clientapp.get_game_layer().call_update_entity_properties(
            entity_id, {"_onGround": pd.is_on_ground}
        )

        # Обновить свойства, если они накопились
        self._clientapp.resend_pending_msgs(entity_id)


class OnRemoteMethodCallClientAppHandler(_ClientAppHandler):
    """Обработчик сообщения о вызове удалённого метода сущности."""

    @override
    def handle(self, msg: Message) -> None:
        """Обработать сообщение о вызове удалённого метода.

        Определяет, к какой сущности или компоненту относится вызов,
        и вызывает соответствующий метод в игровом мире.

        :param msg: Сообщение onRemoteMethodCall.
        """
        logger.debug("%s: %s", self, devonly.func_args_values())

        res = OnRemoteMethodCallEntityMsgParser(self._entity_helper).parse(msg)
        assert res.success
        assert res.result is not None

        pd = res.result
        entity_id = pd.entity_id
        method_name = pd.method_name
        args = pd.arguments

        if pd.comp_prop_desc_name is None:
            self._clientapp.get_game_layer().call_entity_method(
                entity_id, method_name, args
            )
            return

        self._clientapp.get_game_layer().call_component_method(
            entity_id, pd.comp_prop_desc_name, method_name, args
        )


class OnInitSpaceDataClientAppHandler(_ClientAppHandler):
    """Обработчик сообщения initSpaceData."""

    @override
    def handle(self, msg: Message) -> None:
        """Обработать сообщение initSpaceData.

        Сохраняет данные пространства (space_id и пары ключ-значение)
        в игровом слое клиентского приложения.

        :param msg: Сообщение initSpaceData.
        """
        logger.debug("%s: %s", self, devonly.func_args_values())

        res = InitSpaceDataMsgParser().parse(msg)
        assert res.success
        assert res.result is not None

        pd = res.result

        for key, value in pd.pairs.items():
            self._clientapp.get_game_layer().call_set_space_data(
                pd.space_id, key, value
            )


class OnEntityDestroyedClientAppHandler(_ClientAppHandler):
    """Обработчик сообщения об уничтожении сущности."""

    @override
    def handle(self, msg: Message) -> None:
        """Обработать сообщение об уничтожении сущности.

        Вызывает методы ``onDetached`` у компонентов сущности, уведомляет
        игровой слой об уничтожении сущности и снимает сущность с учёта
        в помощнике сущностей.

        :param msg: Сообщение Client::onEntityDestroyed.
        """
        logger.debug("%s: %s", self, devonly.func_args_values())

        res = OnEntityDestroyedEntityMsgParser(self._entity_helper).parse(msg)
        assert res.success
        assert res.result is not None

        pd = res.result
        entity_id = pd.entity_id

        self._clientapp.get_game_layer().call_entity_destroyed(entity_id)

        desc = self._entity_helper.get_entity_descr_by_eid(entity_id)
        for comp_name in desc.component_names:
            self._clientapp.get_game_layer().call_component_method(
                entity_id, comp_name, "onDetached", ()
            )

        self._clientapp.get_game_layer().call_entity_method(entity_id, "onDestroy", ())

        self._entity_helper.on_entity_destroyed(entity_id)


class OnEntityEnterSpaceClientAppHandler(_ClientAppHandler):
    """Обработчик сообщения о входе сущности в пространство."""

    @override
    def handle(self, msg: Message) -> None:
        """Обработать сообщение о входе сущности в пространство.

        :param msg: Сообщение onEntityEnterSpace.
        """
        logger.debug("%s: %s", self, devonly.func_args_values())

        res = OnEntityEnterSpaceEntityMsgParser(self._entity_helper).parse(msg)
        assert res.success
        assert res.result is not None

        pd = res.result
        entity_id = pd.entity_id

        desc = self._entity_helper.get_entity_descr_by_eid(entity_id)

        self._clientapp.get_game_layer().call_update_space_id(pd.space_id)

        self._clientapp.get_game_layer().call_update_entity_properties(
            entity_id,
            {
                "_onGround": pd.is_on_ground,
            },
        )

        self._clientapp.get_game_layer().call_entity_method(
            entity_id, "onEnterSpace", ()
        )

        for comp_name in desc.component_names:
            self._clientapp.get_game_layer().call_component_method(
                entity_id, comp_name, "onEnterSpace", ()
            )


class OnSetEntityPosAndDirClientAppHandler(_ClientAppHandler):
    """Обработчик сообщения об установке позиции и направления сущности."""

    @override
    def handle(self, msg: Message) -> None:
        """Обработать сообщение об установке позиции и направления.

        Обновляет позицию и направление сущности в игровом мире.

        :param msg: Сообщение onSetEntityPosAndDir.
        """
        logger.debug("%s: %s", self, devonly.func_args_values())

        res = OnSetEntityPosAndDirEntityMsgParser(self._entity_helper).parse(msg)
        assert res.success
        assert res.result is not None

        pd = res.result

        self._clientapp.get_game_layer().call_update_entity_properties(
            pd.entity_id,
            {
                "position": pd.position,
                "direction": pd.direction,
            },
        )


class OnEntityLeaveWorldClientAppHandler(_ClientAppHandler):
    """Обработчик сообщения о выходе сущности из мира."""

    @override
    def handle(self, msg: Message) -> None:
        """Обработать сообщение о выходе сущности из мира.

        Вызывает метод ``onLeaveWorld`` у сущности и её компонентов,
        затем уведомляет помощник сущностей о выходе сущности из мира.

        :param msg: Сообщение onEntityLeaveWorld.
        """
        logger.debug("%s: %s", self, devonly.func_args_values())

        res = None
        if msg.id == msgspec.client.onEntityLeaveWorld.id:
            res = OnEntityLeaveWorldEntityMsgParser(self._entity_helper).parse(msg)
        if msg.id == msgspec.client.onEntityLeaveWorldOptimized.id:
            res = OnEntityLeaveWorldOptimizedEntityMsgParser(self._entity_helper).parse(
                msg
            )
        assert res is not None
        assert res.success
        assert res.result is not None

        pd = res.result
        entity_id = pd.entity_id

        desc = self._entity_helper.get_entity_descr_by_eid(entity_id)

        for comp_name in desc.component_names:
            self._clientapp.get_game_layer().call_component_method(
                entity_id, comp_name, "onLeaveWorld", ()
            )

        self._clientapp.get_game_layer().call_entity_method(
            entity_id, "onLeaveWorld", ()
        )

        self._entity_helper.on_entity_leave_world(entity_id)
