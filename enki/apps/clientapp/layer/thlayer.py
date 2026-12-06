"""Threaded layers."""

from __future__ import annotations

import asyncio
import collections
import logging
import queue
import time
from asyncio import AbstractEventLoop
from dataclasses import dataclass
from functools import cached_property
from queue import Empty, Queue
from typing import TYPE_CHECKING, Any, override

from enki import settings
from enki.apps.clientapp.clientapp import ClientApp
from enki.apps.clientapp.gameentity import ClientGameEntity
from enki.apps.clientapp.layer import ilayer
from enki.apps.clientapp.layer.ilayer import IGameLayer, INetLayer, KBEComponentEnum
from enki.misc import devonly
from enki.novalue import NoValue

if TYPE_CHECKING:
    from collections.abc import Callable

    from enki.apps.clientapp.clientapp import ClientApp
    from enki.apps.clientapp.entity_sub_system.ientity_serializer import (
        IEntityRPCSerializer,
    )
    from enki.apps.clientapp.gameentity import ClientGameEntity
    from enki.msg.message import Message

logger = logging.getLogger(__name__)


@dataclass
class QueueCallbackItem:
    """Элемент очереди вызовов между сетевым и игровым трэдами.

    Хранит колбэк и его аргументы, чтобы выполнить вызов в целевом трэде.

    Attributes:
        callback: Функция (или метод), которую нужно вызвать.
        args: Позиционные аргументы для вызова callback.

    """

    callback: Callable  # pyright: ignore[reportMissingTypeArgument]
    args: tuple[Any, ...]  # pyright: ignore[reportExplicitAny]


class GameState:
    """Состояние игрового слоя: сущности, данные игрока и Space Data.

    Не является потокобезопасным: предполагается, что доступ к нему
    происходит только из игрового трэда.
    """

    def __init__(self) -> None:
        """Состояние игрового слоя."""
        self._entities: dict[int, ClientGameEntity] = {}
        # TODO(burov_alexey@mail.ru): [2026-12-01 12:30]:
        # Здесь тип уже из какой-то системы должен быть
        self._player_id: int = NoValue.NO_ENTITY_ID
        self._account_name: str = ""
        self._password: str = ""

        self._session_key: int = NoValue.NO_ID

        self.space_data: dict[int, dict[str, str]] = collections.defaultdict(dict)

    def get_account_name(self) -> str:
        """Вернуть имя аккаунта, использованное при успешном логине.

        Returns:
            str: Имя аккаунта (пустая строка, если логин ещё не выполнен).

        """
        return self._account_name

    def get_password(self) -> str:
        """Вернуть пароль, использованный при успешном логине.

        Returns:
            str: Пароль (пустая строка, если логин ещё не выполнен).

        """
        return self._password

    def set_account_name(self, name: str, password: str) -> None:
        """Сохранить учётные данные после успешного логина.

        Args:
            name: Имя аккаунта.
            password: Пароль.

        """
        self._account_name = name
        self._password = password

    def get_entities(self) -> dict[int, ClientGameEntity]:
        """Вернуть копию словаря всех известных сущностей.

        Returns:
            dict[int, ClientGameEntity]: Отображение id сущности -> сущность.

        """
        return dict(self._entities)

    def get_entity(self, entity_id: int) -> ClientGameEntity:
        """Вернуть сущность по её id.

        Args:
            entity_id: Идентификатор сущности.

        Returns:
            ClientGameEntity: Сущность с указанным id.

        Raises:
            KeyError: Если сущность с таким id не зарегистрирована.

        """
        return self._entities[entity_id]

    def get_player(self) -> ClientGameEntity:
        """Вернуть сущность игрока (player).

        Returns:
            ClientGameEntity: Сущность игрока.

        Raises:
            KeyError: Если игрок ещё не добавлен (player_id == NO_ENTITY_ID
                или сущность была удалена).

        """
        return self.get_entity(self._player_id)

    def add_entity(self, entity: ClientGameEntity) -> None:
        """Добавить сущность в состояние.

        Если сущность является игроком (``entity.isPlayer()``), её id
        запоминается как id игрока.

        Args:
            entity: Добавляемая сущность.

        """
        self._entities[entity.id] = entity
        if entity.isPlayer():
            self._player_id = entity.id

    def get_session_key(self) -> int:
        return self._session_key

    def set_session_key(self, session_key: int) -> None:
        self._session_key = session_key

    def delete_entity(self, entity_id: int) -> None:
        """Удалить сущность из состояния.

        Если удаляется сущность игрока, id игрока сбрасывается в
        ``NoValue.NO_ENTITY_ID``.

        Args:
            entity_id: Идентификатор удаляемой сущности.

        Raises:
            KeyError: Если сущность с таким id не зарегистрирована.

        """
        entity = self._entities[entity_id]
        del self._entities[entity_id]
        if entity.isPlayer():
            self._player_id = NoValue.NO_ENTITY_ID

    def get_player_id(self) -> int:
        """Вернуть id сущности игрока.

        Returns:
            int: id игрока или ``NoValue.NO_ENTITY_ID``, если игрок
                ещё не добавлен.

        """
        return self._player_id


# TODO(burov_alexey@mail.ru): [2022-11-21 15:40]
# Здесь сразу сделана и игровая реализация и будет и трэды. Я бы ботву
# с тредами здесь остваил, а игру реализоваывал бы уже в отельном модуле.
# Трэдовая реализация, а рядом абстрактные методы для реализации.


class ThreadedGameLayer(IGameLayer):
    """Игровой слой в отдельном трэде.

    Все методы-колбэки, вызываемые из сетевого трэда, лишь кладут задачу
    в очередь; фактическая обработка происходит в игровом трэде через
    :meth:`sync_layers`.
    """

    def __init__(
        self,
        entity_cls_by_name: dict[str, type[ClientGameEntity]],
        queue: Queue[QueueCallbackItem],
    ) -> None:
        """Конструктор игрового слоя.

        Args:
            entity_cls_by_name: Классы сущностей по их именам (используются
                при создании сущностей по сообщениям от сервера).
            queue: Очередь вызовов, выполняемых в игровом трэде.

        """
        self._entity_cls_by_name: dict[str, type[ClientGameEntity]] = entity_cls_by_name
        self._game_state: GameState = GameState()
        self._queue: Queue[QueueCallbackItem] = queue

    @property
    def net(self) -> ThreadedNetLayer:
        return ilayer.get_net_layer()

    # TODO(burov_alexey@mail.ru): [2023-01-18 10:24]
    # Этот метод в каждом слое есть. Нужно разобраться и оставить только в одном.
    def call_in_game_thread(self, callback: Callable, args: tuple[Any, ...]) -> None:
        """Поставить вызов в очередь игрового трэда.

        Args:
            callback: Функция, которую нужно выполнить в игровом трэде.
            args: Позиционные аргументы для callback.

        Raises:
            SystemExit: Если очередь переполнена (``queue.Full``). Пока
                приложение намеренно завершается, чтобы на отладке поймать
                проблему с переполнением очереди.

        """
        item = QueueCallbackItem(callback, args)
        try:
            self._queue.put_nowait(item)
        except queue.Full as err:
            logger.error("[%s] %s", self, devonly.func_args_values(), exc_info=True)
            # TODO(burov_alexey@mail.ru): [2022-11-22 11:24]
            # Пока заваливать приложение, чтобы на отладке поймать подобную проблему
            raise SystemExit(err)

    def get_game_state(self) -> GameState:
        """Вернуть состояние игрового слоя.

        Returns:
            GameState: Текущее состояние (сущности, данные игрока,
                Space Data).

        """
        return self._game_state

    def sync_layers(self, time_frame: float = settings.GAME_TICK) -> int:
        """Прочитать и обработать сообщения из очереди за указанное время.

        Из-за GIL часть времени отдаётся сетевому трэду, чтобы он успел
        создать события, а затем эти события потребляются. Обработка
        идёт в течение ``time_frame`` секунд.

        Args:
            time_frame: Длительность обработки в секундах (по умолчанию
                ``settings.GAME_TICK``).

        Returns:
            int: Количество обработанных сообщений (вызовов) из очереди.

        """
        net_frame = time_frame / 3
        consume_frame = time_frame / 3

        cntr = 0
        stop_sync_time = time.time() + time_frame
        while time.time() < stop_sync_time:
            # Из-за GIL нужно часть времени отдавать сетевому трэду, чтобы
            # он создал события, а затем уже потребить эти события.
            stop_consume_time = time.time() + consume_frame
            while time.time() < stop_consume_time:
                # Обязательно нужна блокировка, иначе на соседний трэд в обще
                # не переключится, если очередь пустая. Таймаут тоже нужен
                # обязательно, т.к. можно в тестах выхватить дэдлок (попасть
                # на пустою очередь от сервера, сервер ждёт от клиента
                # сообщение, а клиент может зависнуть в этой точке, ожидая
                # сообщения от сервера).
                try:
                    item = self._queue.get(block=True, timeout=net_frame)
                except Empty:
                    continue
                item.callback(*item.args)
                cntr += 1
            time.sleep(net_frame)

        return cntr

    # *** Сущность создана ***
    @override
    def call_entity_created(
        self, entity_id: int, entity_cls_name: str, session_key: int | None = None
    ) -> None:
        """Сообщить, что сущность создана (вызов из сетевого трэда).

        Метод потокобезопасен: задача кладётся в очередь игрового трэда.

        Args:
            entity_id: Идентификатор созданной сущности.
            entity_cls_name: Имя класса сущности (ключ в ``entity_cls_by_name``)
            session_key: Сессионный ключ для сущности-прокси (если она создана)

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        self.call_in_game_thread(  # pyright: ignore[reportUnknownMemberType]
            self._on_call_entity_created,
            (entity_id, entity_cls_name, session_key),
        )

    def _on_call_entity_created(
        self, entity_id: int, entity_cls_name: str, session_key: int | None
    ) -> None:
        """Создать сущность и добавить её в состояние (в игровом трэде).

        Args:
            entity_id: Идентификатор созданной сущности.
            entity_cls_name: Имя класса сущности.
            session_key: Сессионный ключ для сущности-прокси (если она создана)

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        # TODO(burov_alexey@mail.ru): [2026-02-10 20:02]
        # Это должна быть отдельна сущность EntityManager
        e_cls: type[ClientGameEntity] = self._entity_cls_by_name[entity_cls_name]
        is_player = session_key is not None
        entity = e_cls(entity_id, is_player, self.net)

        self._game_state.add_entity(entity)

        if session_key is not None:
            self._game_state.set_session_key(session_key)

    # *** Сущность уничтожена ***
    def call_entity_destroyed(self, entity_id: int) -> None:
        """Сущность уничтожена (вызов в сетевом трэде).

        Метод потокобезопасен: задача кладётся в очередь игрового трэда.

        Args:
            entity_id: Идентификатор уничтоженной сущности.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        self.call_in_game_thread(self._on_call_entity_destroyed, (entity_id,))

    def _on_call_entity_destroyed(self, entity_id: int) -> None:
        """Удалить сущность из состояния (вызов в игровом трэде).

        Args:
            entity_id: Идентификатор уничтоженной сущности.

        Raises:
            KeyError: Если сущность с таким id не зарегистрирована.

        """
        # TODO(burov_alexey@mail.ru): [2022-11-18 12:57]
        # На начальных итерациях хватит и такого
        self._game_state.delete_entity(entity_id)

    # *** Вызов метода сущности ***
    @override
    def call_entity_method(
        self, entity_id: int, method_name: str, *args: tuple[Any, ...]
    ) -> None:
        """Получен вызов удалённого метода (вызов в сетевом трэде).

        Метод потокобезопасен: задача кладётся в очередь игрового трэда.

        Args:
            entity_id: Идентификатор сущности, чей метод вызывается.
            method_name: Имя вызываемого удалённого метода.
            *args: Аргументы метода.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        self.call_in_game_thread(
            self._on_call_entity_method, (entity_id, method_name, args)
        )

    @override
    def _on_call_entity_method(
        self, entity_id: int, method_name: str, *args: tuple[Any, ...]
    ) -> None:
        """Вызвать удалённый метод сущности (вызов в игровом трэде).

        Args:
            entity_id: Идентификатор сущности.
            method_name: Имя вызываемого удалённого метода.
            *args: Аргументы метода.

        Raises:
            KeyError: Если сущность с таким id не зарегистрирована.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        entity = self._game_state.get_entity(entity_id)
        entity.__on_remote_call__(method_name, args)

    # *** Обновить свойства сущности ***
    def update_entity_properties(
        self, entity_id: int, properties: dict[str, Any]
    ) -> None:
        """Обновить свойства сущности (вызов в сетевом трэде).

        Метод потокобезопасен: задача кладётся в очередь игрового трэда.

        Args:
            entity_id: Идентификатор сущности.
            properties: Новые значения свойств (имя -> значение).

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        self.call_in_game_thread(
            self._on_update_entity_properties, (entity_id, properties)
        )

    def _on_update_entity_properties(
        self, entity_id: int, properties: dict[str, Any]
    ) -> None:
        """Применить обновление свойств сущности (в игровом трэде).

        Args:
            entity_id: Идентификатор сущности.
            properties: Новые значения свойств (имя -> значение).

        Raises:
            KeyError: Если сущность с таким id не зарегистрирована.

        """
        entity = self._game_state.get_entity(entity_id)
        entity.__on_update_properties__(properties)

    # *** Обновить свойства компонента-атрибута сущности ***
    def update_component_properties(
        self, entity_id: int, component_name: str, properties: dict[str, Any]
    ) -> None:
        """Обновить свойства компонента-атрибута сущности (в сетевом трэде).

        Метод потокобезопасен: задача кладётся в очередь игрового трэда.

        Args:
            entity_id: Идентификатор сущности.
            component_name: Имя компонента-атрибута.
            properties: Новые значения свойств компонента (имя -> значение).

        """
        self.call_in_game_thread(
            self._on_update_component_properties,
            (entity_id, component_name, properties),
        )

    def _on_update_component_properties(
        self, entity_id: int, component_name: str, properties: dict[str, Any]
    ) -> None:
        """Применить обновление свойств компонента (в игровом трэде).

        Args:
            entity_id: Идентификатор сущности.
            component_name: Имя компонента-атрибута.
            properties: Новые значения свойств компонента (имя -> значение).

        Raises:
            KeyError: Если сущность с таким id не зарегистрирована.

        """
        entity = self._game_state.get_entity(entity_id)
        entity.__on_update_component_properties__(component_name, properties)

    # *** Вызов метода компонента-атрибута сущности ***
    def call_component_method(
        self,
        entity_id: int,
        component_name: str,
        method_name: str,
        *args: tuple[Any, ...],
    ) -> None:
        """Получен вызов метода компонента-атрибута (в сетевом трэде).

        Метод потокобезопасен: задача кладётся в очередь игрового трэда.

        Args:
            entity_id: Идентификатор сущности.
            component_name: Имя компонента-атрибута.
            method_name: Имя вызываемого метода компонента.
            *args: Аргументы метода.

        """
        self.call_in_game_thread(
            self._on_call_component_method,
            (entity_id, component_name, method_name, args),
        )

    def _on_call_component_method(
        self,
        entity_id: int,
        component_name: str,
        method_name: str,
        *args: tuple[Any, ...],
    ) -> None:
        """Вызвать удалённый метод компонента (в игровом трэде).

        Args:
            entity_id: Идентификатор сущности.
            component_name: Имя компонента-атрибута.
            method_name: Имя вызываемого метода компонента.
            *args: Аргументы метода.

        Raises:
            KeyError: Если сущность с таким id не зарегистрирована.

        """
        entity = self._game_state.get_entity(entity_id)
        entity.__on_component_remote_call__(component_name, method_name, args)

    # *** Сообщает, что компонент привязался к сущности ***
    def call_component_onAttached(self, entity_id: int, component_name: str) -> None:
        """Сообщить, что компонент привязался к сущности (в сетевом трэде).

        Метод потокобезопасен: задача кладётся в очередь игрового трэда.

        Args:
            entity_id: Идентификатор сущности.
            component_name: Имя компонента-атрибута.

        """
        self.call_in_game_thread(
            self._on_call_component_onAttached, (entity_id, component_name)
        )

    def _on_call_component_onAttached(
        self, entity_id: int, component_name: str
    ) -> None:
        """Вызвать ``onAttached`` компонента (в игровом трэде).

        Args:
            entity_id: Идентификатор сущности.
            component_name: Имя компонента-атрибута.

        Raises:
            KeyError: Если сущность с таким id не зарегистрирована.

        """
        entity = self._game_state.get_entity(entity_id)
        entity.__on_component_remote_call__(component_name, "onAttached", (entity,))

    """ Выставить Space Data значение """

    def call_set_space_data(self, space_id: int, key: str, value: str) -> None:
        """Выставить значение Space Data (в сетевом трэде).

        Метод потокобезопасен: задача кладётся в очередь игрового трэда.

        Args:
            space_id: Идентификатор пространства.
            key: Ключ Space Data.
            value: Значение.

        """
        self.call_in_game_thread(self._on_call_set_space_data, (space_id, key, value))

    @override
    def _on_call_set_space_data(self, space_id: int, key: str, value: str) -> None:
        """Записать значение Space Data (в игровом трэде).

        Args:
            space_id: Идентификатор пространства.
            key: Ключ Space Data.
            value: Значение.

        """
        self._game_state.space_data[space_id][key] = value

    """ Удалить Space Data значение """

    def call_delete_space_data(self, space_id: int, key: str) -> None:
        """Удалить значение Space Data (в сетевом трэде).

        Метод потокобезопасен: задача кладётся в очередь игрового трэда.

        Args:
            space_id: Идентификатор пространства.
            key: Ключ Space Data.

        """
        self.call_in_game_thread(self._on_call_delete_space_data, (space_id, key))

    def _on_call_delete_space_data(self, space_id: int, key: str) -> None:
        """Удалить значение Space Data (в игровом трэде).

        Args:
            space_id: Идентификатор пространства.
            key: Ключ Space Data.

        Raises:
            KeyError: Если ключ отсутствует (для вызовов от сервера это
                не ожидается — данные не должны повреждаться).

        """
        # От сервера вызовы должны приходить без повреждения данных (т.е.
        # удаление не сущенствующего ключа не возможно)
        del self._game_state.space_data[space_id][key]

    """Ответы на различные действия."""

    @override
    def on_login(
        self,
        account_name: str,
        password: str,
        success: bool,
        reason: str,
    ) -> None:
        """Обработать результат логина (вызов в игровом трэде).

        При успешном логине учётные данные сохраняются в состоянии.

        Args:
            account_name: Имя аккаунта.
            password: Пароль.
            success: Успешен ли логин.
            reason: Текстовое описание результата.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        if success:
            self._game_state.set_account_name(account_name, password)
            return

    @override
    def on_bind_account_email(self, success: bool, reason: str) -> None:
        """Обработать результат привязки email к аккаунту (в игровом трэде).

        Args:
            success: Успешна ли операция.
            reason: Текстовое описание результата.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())

    @override
    def on_relogin(self, success: bool, reason: str) -> None:
        """Обработать результат повторного логина на Baseapp (в игровом трэде).

        Args:
            success: Успешен ли релогин.
            reason: Текстовое описание результата.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())

    @override
    def on_create_account(self, success: bool, data: bytes, reason: str) -> None:
        """Обработать результат создания аккаунта (в игровом трэде).

        Args:
            success: Успешна ли операция.
            data: Данные ответа сервера.
            reason: Текстовое описание результата.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())

    @override
    def on_reset_password(self, success: bool, reason: str) -> None:
        """Обработать результат сброса пароля (в игровом трэде).

        Args:
            success: Успешна ли операция.
            reason: Текстовое описание результата.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())

    @override
    def on_set_new_password(self, success: bool, newpassword: str, reason: str) -> None:
        """Обработать результат установки нового пароля (в игровом трэде).

        Args:
            success: Успешна ли операция.
            newpassword: Новый пароль
            reason: Текстовое описание результата.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        if success:
            self.get_game_state().set_account_name(
                self.get_game_state().get_account_name(), newpassword
            )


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
        queue: Queue[QueueCallbackItem],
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

        # Эта петля запущена в отдельном сетевом трэде. Ссылка на неё
        # используется в игровом трэде для отправки из игрового трэда
        # в сетевой вызовов.
        self._loop = loop
        # Очередь нужна для отправки вызовов из сетевого треда с loop в игровой
        # тред.
        self._queue = queue

        self._clientapp: ClientApp = client_app

    @cached_property
    def game(self) -> ThreadedGameLayer:
        """Игровой слой, связанный с этим сетевым слоем.

        Returns:
            ThreadedGameLayer: Экземпляр игрового слоя, полученный из
                ``ilayer.get_game_layer()``.

        """
        return ilayer.get_game_layer()

    def call_in_game_thread(
        self,
        callback: Callable,  # pyright: ignore[reportMissingTypeArgument, reportUnknownParameterType]
        args: tuple[Any, ...],  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Поставить вызов в очередь игрового трэда.

        Args:
            callback: Функция, которую нужно выполнить в игровом трэде.
            args: Позиционные аргументы для callback.

        Raises:
            SystemExit: Если очередь переполнена (``queue.Full``). Пока
                приложение намеренно завершается, чтобы на отладке поймать
                проблему с переполнением очереди.

        """
        item = QueueCallbackItem(callback, args)
        try:
            self._queue.put_nowait(item)
        except queue.Full as err:
            logger.error("[%s] %s", self, devonly.func_args_values())
            # TODO(burov_alexey@mail.ru): [2022-11-22 11:24]
            # Пока заваливать приложение, чтобы на отладке поймать подобную проблему
            raise SystemExit from err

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
        method: Callable
        if kbe_component == KBEComponentEnum.BASE:
            method = getattr(entity_rpc_serializer.base, method_name)
        else:
            method = getattr(entity_rpc_serializer.cell, method_name)

        msg: Message = method(entity_id, *args)

        self._clientapp.baseapp_client.send_message(msg)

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
        self._clientapp.send_message(msg)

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
            self.call_in_game_thread(  # pyright: ignore[reportUnknownMemberType]
                callback=self.game.on_login,
                args=(username, password, False, res.text),
            )
            return

        self.call_in_game_thread(  # pyright: ignore[reportUnknownMemberType]
            self.game.on_login,
            (username, password, True, res.text),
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

        self.call_in_game_thread(  # pyright: ignore[reportUnknownMemberType]
            self.game.on_relogin,
            (res.success, res.text),
        )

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
            self.call_in_game_thread(  # pyright: ignore[reportUnknownMemberType]
                self.game.on_create_account,
                (False, b"", res.text),
            )
            return

        self.call_in_game_thread(  # pyright: ignore[reportUnknownMemberType]
            self.game.on_create_account,
            (res.success, res.result.data, res.text),
        )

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

        self.call_in_game_thread(  # pyright: ignore[reportUnknownMemberType]
            self.game.on_reset_password, (res.success, res.text)
        )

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

        self.call_in_game_thread(  # pyright: ignore[reportUnknownMemberType]
            self.game.on_bind_account_email, (res.success, res.text)
        )

    """Задать новый пароль."""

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

        self.call_in_game_thread(  # pyright: ignore[reportUnknownMemberType]
            self.game.on_set_new_password, (res.success, newpassword, res.text)
        )
