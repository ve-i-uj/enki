"""Классы для коммуникации между разными игровыми слоями (сетевым и игровым/GUI).

Инкапсулирует межтредовое взаимодействие.
"""

from __future__ import annotations

import asyncio
import logging
from asyncio import AbstractEventLoop
from typing import TYPE_CHECKING, Any, Callable, override

from enki import settings
from enki.apps.clientapp.iclientapp.ilayer import (
    IGameLayer,
    INetLayer,
    KBEComponentEnum,
)
from enki.misc import devonly

if TYPE_CHECKING:
    from asyncio.events import AbstractEventLoop
    from collections.abc import Callable

    from enki.apps.clientapp.netlayer.clientapp import ClientApp
    from enki.apps.clientapp.netlayer.entity_sub_system.ientity_rpc_serializer import (
        IEntityRPCSerializer,
    )
    from enki.msg.message import Message


logger = logging.getLogger(__name__)


class ThreadedNetLayer(INetLayer):
    """Сетевой слой.

    Его колбэки срабатывают в трэде с event loop.

    Слой сам создаёт и останавливает клиентов серверных компонентов
    (LoginappClient и BaseappClient) и владеет ими.
    """

    def __init__(
        self,
        client_app: ClientApp,
        entity_serializer_cls_by_name: dict[str, type[IEntityRPCSerializer]],
        loop: AbstractEventLoop,
    ) -> None:
        """Конструктор сетевого слоя.

        Args:
            client_app: ClientApp.
            entity_serializer_cls_by_name: Классы сериализаторов RPC-методов
                по именам сущностей.
            loop: Event loop сетевого трэда.
            queue: Очередь вызовов в игровой трэд.

        """
        # Экземпляры сериализаторов создаются один раз на сетевой слой
        self._eserializer_by_name: dict[str, IEntityRPCSerializer] = {
            name: cls() for name, cls in entity_serializer_cls_by_name.items()
        }

        # Эта петля запущена в отдельном сетевом трэде
        self._loop: AbstractEventLoop = loop

        # атрибут для связи с сервером
        self._clientapp: ClientApp = client_app
        # атрибут для связи с игровым тредом
        self._game_layer: IGameLayer | None = None

    def _get_game_layer(self) -> IGameLayer:
        """Игровой слой, связанный с этим сетевым слоем.

        Returns:
            IGameLayer: Экземпляр игрового слоя

        """
        assert self._game_layer is not None
        return self._game_layer

    def set_game_layer(self, game_layer: IGameLayer) -> None:
        self._game_layer = game_layer

    @override
    def call_entity_remote_method(
        self,
        entity_cls_name: str,
        entity_id: int,
        kbe_component: KBEComponentEnum,
        method_name: str,
        args: tuple[Any, ...],  # pyright: ignore[reportExplicitAny],
    ) -> None:
        """Вызвать удалённый метод сущности на сервере.

        Планирует корутину в event loop сетевого трэда; фактическая
        отправка сообщения выполняется там.

        Args:
            entity_cls_name: Имя класса сущности (ключ в
                ``entity_serializer_cls_by_name``).
            entity_id: Идентификатор сущности.
            kbe_component: Компонент, которому принадлежит метод
                (BASE или CELL).
            method_name: Имя вызываемого удалённого метода.
            args: Аргументы метода.

        """
        _ = asyncio.run_coroutine_threadsafe(
            self._on_call_entity_remote_method(
                entity_cls_name, entity_id, kbe_component, method_name, args
            ),
            self._loop,
        )

    @override
    async def _on_call_entity_remote_method(
        self,
        entity_cls_name: str,
        entity_id: int,
        kbe_component: KBEComponentEnum,
        method_name: str,
        args: tuple[Any, ...],  # pyright: ignore[reportExplicitAny],
    ) -> None:
        """Колбэк, вызванный в сетевом трэде.

        Сериализует вызов в сообщение и отправляет его на Baseapp.

        Args:
            entity_cls_name: Имя класса сущности.
            entity_id: Идентификатор сущности.
            kbe_component: Компонент, которому принадлежит метод
                (BASE или CELL).
            method_name: Имя вызываемого удалённого метода.
            args: Аргументы метода.

        """
        entity_rpc_serializer = self._eserializer_by_name[entity_cls_name]
        if kbe_component == KBEComponentEnum.BASE:
            method: Callable[..., Message] = getattr(
                entity_rpc_serializer.base, method_name
            )
        else:
            method: Callable[..., Message] = getattr(
                entity_rpc_serializer.cell, method_name
            )

        msg = method(entity_id, *args)
        raise NotImplementedError

    """Сделать удалённый вызов компонентета."""

    def call_component_remote_method(
        self,
        entity_cls_name: str,
        entity_id: int,
        kbe_component: KBEComponentEnum,
        owner_attr_name: str,
        method_name: str,
        args: tuple[Any, ...],  # pyright: ignore[reportExplicitAny],
    ) -> None:
        """Вызвать удалённый метод компонента на сервере.

        Планирует корутину в event loop сетевого трэда; фактическая
        отправка сообщения выполняется там.

        Args:
            entity_cls_name: Имя класса сущности.
            entity_id: Идентификатор сущности.
            kbe_component: Компонент, которому принадлежит метод
                (BASE или CELL).
            owner_attr_name: Имя атрибута-владельца компонента в сущности.
            method_name: Имя вызываемого метода компонента.
            args: Аргументы метода.

        """
        _ = asyncio.run_coroutine_threadsafe(
            self._on_call_component_remote_method(
                entity_cls_name,
                entity_id,
                kbe_component,
                owner_attr_name,
                method_name,
                args,
            ),
            self._loop,
        )

    async def _on_call_component_remote_method(
        self,
        entity_cls_name: str,
        entity_id: int,
        kbe_component: KBEComponentEnum,
        owner_attr_name: str,
        method_name: str,
        args: tuple[Any, ...],  # pyright: ignore[reportExplicitAny],
    ) -> None:
        """Вызов в сетевом трэде.

        Сериализует вызов метода компонента в сообщение и отправляет его
        на Baseapp.

        Args:
            entity_cls_name: Имя класса сущности.
            entity_id: Идентификатор сущности.
            kbe_component: Компонент, которому принадлежит метод
                (BASE или CELL).
            owner_attr_name: Имя атрибута-владельца компонента в сущности.
            method_name: Имя вызываемого метода компонента.
            args: Аргументы метода.

        """
        serializer: IEntityRPCSerializer = self._eserializer_by_name[entity_cls_name]
        comp_serializer = serializer.get_component_by_name(owner_attr_name)
        if kbe_component == KBEComponentEnum.BASE:
            method: Callable = getattr(comp_serializer.base, method_name)
        else:
            method: Callable = getattr(comp_serializer.cell, method_name)
        msg: Message = method(entity_id, *args)

        raise NotImplementedError

    """Залогиниться на игровом сервере."""

    @override
    def call_login(self, username: str, password: str) -> None:
        """Залогиниться на игровом сервере (вызов в игровом трэде).

        Планирует корутину в event loop сетевого трэда; фактическая
        работа с Loginapp/Baseapp выполняется там.

        Args:
            username: Имя аккаунта.
            password: Пароль.

        """
        _ = asyncio.run_coroutine_threadsafe(
            self._on_call_login(username, password), self._loop
        )

    @override
    async def _on_call_login(self, username: str, password: str) -> None:
        """Вызов в сетевом трэде.

        Подключается к Loginapp, выполняет логин, затем подключается к
        Baseapp и выполняет ``loginBaseapp``. Результат (успех/ошибка)
        передаётся в игровой трэд через :meth:`on_login`.

        Args:
            username: Имя аккаунта.
            password: Пароль.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())

        res = await self._clientapp.login(
            account_name=username,
            password=password,
            client_data=settings.CLIENT_DATA,
            entitydefs_hash=settings.ENTITYDEFS_HASH,
            force_login=settings.FORCE_LOGIN,
            wait_seconds=settings.WAITING_FOR_SERVER_TIMEOUT,
        )

        if not res.success:
            self._get_game_layer().on_login(
                username,
                password,
                False,
                res.text,
            )
            return

        self._get_game_layer().on_login(
            account_name=username, password=password, success=True, reason=res.text
        )

    """Перелогиниться на Baseapp."""

    @override
    def call_relogin(self, username: str, password: str) -> None:
        """Перелогиниться на Baseapp (вызов в игровом трэде).

        Планирует корутину в event loop сетевого трэда; фактическая работа
        с Baseapp выполняется там. Ответ передаётся в игровой трэд через
        :meth:`ThreadedGameLayer.on_relogin`.
        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        _ = asyncio.run_coroutine_threadsafe(
            self._on_call_relogin(username, password), self._loop
        )

    @override
    async def _on_call_relogin(self, username: str, password: str) -> None:
        """Выполнить повторный логин на Baseapp (вызов в сетевом трэде).

        Берёт учётные данные и данные для релогина (``rnd_uuid`` и
        ``entity_id``) из игрового состояния и запрашивает
        ``Baseapp::reloginBaseapp``. Результат передаётся в игровой трэд
        через :meth:`ThreadedGameLayer.on_relogin`.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())

        res = await self._clientapp.relogin_baseapp(
            username,
            password,
            wait_seconds=settings.WAITING_FOR_SERVER_TIMEOUT,
        )

        self._get_game_layer().on_relogin(res.success, res.text)

    """Создать аккаунт."""

    @override
    def call_create_account(self, username: str, password: str) -> None:
        """Создать аккаунт (вызов в игровом трэде).

        Планирует корутину в event loop сетевого трэда; фактическая
        работа с Loginapp выполняется там.

        Args:
            username: Имя аккаунта.
            password: Пароль.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        _ = asyncio.run_coroutine_threadsafe(
            self._on_call_create_account(username, password), self._loop
        )

    @override
    async def _on_call_create_account(self, username: str, password: str) -> None:
        """Вызов в сетевом трэде.

        Создаёт аккаунт через Loginapp. Результат передаётся в игровой
        трэд через :meth:`ThreadedGameLayer.on_create_account`.

        Args:
            username: Имя аккаунта.
            password: Пароль.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())

        res = await self._clientapp.create_account(
            account_name=username,
            password=password,
            create_account_data=settings.CLIENT_DATA,
            wait_seconds=settings.WAITING_FOR_SERVER_TIMEOUT,
        )

        if res.result is None:
            self._get_game_layer().on_create_account(False, b"", res.text)
            return

        self._get_game_layer().on_create_account(res.success, res.result.data, res.text)

    """Скинуть пароль."""

    @override
    def call_reset_password(self, username: str) -> None:
        """Запросить сброс пароля (вызов в игровом трэде).

        Планирует корутину в event loop сетевого трэда; фактическая
        работа с Loginapp выполняется там.

        Args:
            username: Имя аккаунта.

        """
        _ = asyncio.run_coroutine_threadsafe(
            self._on_call_reset_password(username), self._loop
        )

    @override
    async def _on_call_reset_password(self, username: str) -> None:
        """Вызов в сетевом трэде.

        Запрашивает сброс пароля через Loginapp. Результат передаётся
        в игровой трэд через ``game.on_reset_password``.

        Args:
            username: Имя аккаунта.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())

        res = await self._clientapp.reset_password(
            account_name=username,
            wait_seconds=settings.WAITING_FOR_SERVER_TIMEOUT,
        )

        self._get_game_layer().on_reset_password(res.success, res.text)

    """Привязать попробовать email к аккаунту."""

    @override
    def call_bind_account_email(
        self, entity_id: int, password: str, email: str
    ) -> None:
        """Запросить привязку email к аккаунту (вызов в игровом трэде).

        Планирует корутину в event loop сетевого трэда; фактическая
        работа с Baseapp выполняется там.

        Args:
            entity_id: Идентификатор сущности аккаунта.
            password: Пароль.
            email: Привязываемый email.

        """
        _ = asyncio.run_coroutine_threadsafe(
            self._on_call_bind_account_email(entity_id, password, email),
            self._loop,
        )

    @override
    async def _on_call_bind_account_email(
        self, entity_id: int, password: str, email: str
    ) -> None:
        """Вызов в сетевом трэде.

        Отправляет запрос на привязку email через Baseapp. Результат
        передаётся в игровой трэд через ``game.on_bind_account_email``.

        Args:
            entity_id: Идентификатор сущности аккаунта.
            password: Пароль.
            email: Привязываемый email.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())

        res = await self._clientapp.bind_account_email(
            entity_id=entity_id,
            password=password,
            email=email,
            wait_seconds=settings.WAITING_FOR_SERVER_TIMEOUT,
        )

        self._get_game_layer().on_bind_account_email(res.success, res.text)

    """Задать новый пароль."""

    @override
    def call_set_new_password(
        self, entity_id: int, oldpassword: str, newpassword: str
    ) -> None:
        """Запросить установку нового пароля (вызов в игровом трэде).

        Планирует корутину в event loop сетевого трэда; фактическая
        работа с Baseapp выполняется там.

        Args:
            entity_id: Идентификатор сущности аккаунта.
            oldpassword: Текущий пароль.
            newpassword: Новый пароль.

        """
        _ = asyncio.run_coroutine_threadsafe(
            self._on_call_set_new_password(entity_id, oldpassword, newpassword),
            self._loop,
        )

    @override
    async def _on_call_set_new_password(
        self, entity_id: int, oldpassword: str, newpassword: str
    ) -> None:
        """Вызов в сетевом трэде.

        Отправляет запрос на установку нового пароля через Baseapp.
        Результат передаётся в игровой трэд через
        ``game.on_set_new_password``.

        Args:
            entity_id: Идентификатор сущности аккаунта.
            oldpassword: Текущий пароль.
            newpassword: Новый пароль.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())

        res = await self._clientapp.set_new_password(
            entity_id=entity_id,
            old_password=oldpassword,
            new_password=newpassword,
            wait_seconds=settings.WAITING_FOR_SERVER_TIMEOUT,
        )

        self._get_game_layer().on_set_new_password(res.success, newpassword, res.text)
