"""Классы для коммуникации между разными игровыми слоями (сетевым и игровым/GUI).

Инкапсулирует межтредовое взаимодействие.
"""

from __future__ import annotations

import collections
import logging
import queue
import time
from dataclasses import dataclass
from queue import Empty, Queue
from typing import TYPE_CHECKING, Any, Callable, cast, override

from enki import settings
from enki.apps.clientapp.iclientapp import IGameLayer, IGameLayerEvents, IGameState
from enki.misc import devonly
from enki.novalue import NoValue

if TYPE_CHECKING:
    from collections.abc import Callable

    from enki.apps.clientapp.iclientapp import IKBEClientEntity, INetLayer

    from .gameentity import ClientGameEntity


logger = logging.getLogger(__name__)

__all__ = [
    "GameState",
    "QueueCallbackItem",
    "ThreadedGameLayer",
]


class GameState(IGameState):
    """Состояние игрового слоя: сущности, данные игрока и Space Data.

    Не является потокобезопасным: предполагается, что доступ к нему
    происходит только из игрового трэда.
    """

    def __init__(self) -> None:
        """Инициализировать состояние игрового слоя."""
        logger.debug("[%s] %s", self, devonly.func_args_values())
        self._entities: dict[int, ClientGameEntity] = {}
        # TODO(burov_alexey@mail.ru): [2026-12-01 12:30]:
        # Здесь тип уже из какой-то системы должен быть
        self._player_id: int = NoValue.NO_ENTITY_ID
        self._account_name: str = ""
        self._password: str = ""

        self._session_key: int = NoValue.NO_ID

        self._space_data: dict[int, dict[str, str]] = collections.defaultdict(dict)

        self._space_id: int = NoValue.NO_SPACE_ID

    @override
    def get_space_id(self) -> int:
        """Вернуть текущий идентификатор пространства (Space ID).

        Returns:
            int: Идентификатор пространства или ``NoValue.NO_SPACE_ID``,
                если Space ID ещё не установлен.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        return self._space_id

    @override
    def set_space_id(self, space_id: int) -> None:
        """Установить текущий идентификатор пространства (Space ID).

        Args:
            space_id: Новый идентификатор пространства.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        self._space_id = space_id

    @override
    def get_account_name(self) -> str:
        """Вернуть имя аккаунта, использованное при успешном логине.

        Returns:
            str: Имя аккаунта (пустая строка, если логин ещё не выполнен).

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        return self._account_name

    @override
    def get_password(self) -> str:
        """Вернуть пароль, использованный при успешном логине.

        Returns:
            str: Пароль (пустая строка, если логин ещё не выполнен).

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        return self._password

    @override
    def set_account_name(self, name: str, password: str) -> None:
        """Сохранить учётные данные после успешного логина.

        Args:
            name: Имя аккаунта.
            password: Пароль.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        self._account_name = name
        self._password = password

    @override
    def get_entities(self) -> dict[int, IKBEClientEntity]:
        """Вернуть копию словаря всех известных сущностей.

        Returns:
            dict[int, IKBEClientEntity]: Отображение id сущности -> сущность.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        return dict(self._entities.items())

    @override
    def get_entity(self, entity_id: int) -> ClientGameEntity:
        """Вернуть сущность по её id.

        Args:
            entity_id: Идентификатор сущности.

        Returns:
            ClientGameEntity: Сущность с указанным id.

        Raises:
            KeyError: Если сущность с таким id не зарегистрирована.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        return self._entities[entity_id]

    @override
    def get_player(self) -> ClientGameEntity:
        """Вернуть сущность игрока (player).

        Returns:
            ClientGameEntity: Сущность игрока.

        Raises:
            KeyError: Если игрок ещё не добавлен (player_id == NO_ENTITY_ID
                или сущность была удалена).

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        return self.get_entity(self._player_id)

    @override
    def add_entity(self, entity: IKBEClientEntity) -> None:
        """Добавить сущность в состояние.

        Если сущность является игроком (``entity.isPlayer()``), её id
        запоминается как id игрока.

        Args:
            entity: Добавляемая сущность.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        entity = cast("ClientGameEntity", entity)
        self._entities[entity.id] = entity
        if entity.isPlayer():
            self._player_id = entity.id

    @override
    def get_session_key(self) -> int:
        """Вернуть ключ сессии после логина на Baseapp.

        Returns:
            int: Ключ сессии или ``NoValue.NO_ID``, если логин ещё
                не выполнен.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        return self._session_key

    @override
    def set_session_key(self, session_key: int) -> None:
        """Установить ключ сессии после логина на Baseapp.

        Args:
            session_key: Ключ сессии.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        self._session_key = session_key

    @override
    def delete_entity(self, entity_id: int) -> None:
        """Удалить сущность из состояния.

        Если удаляется сущность игрока, id игрока сбрасывается в
        ``NoValue.NO_ENTITY_ID``.

        Args:
            entity_id: Идентификатор удаляемой сущности.

        Raises:
            KeyError: Если сущность с таким id не зарегистрирована.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        entity = self._entities[entity_id]
        del self._entities[entity_id]
        if entity.isPlayer():
            self._player_id = NoValue.NO_ENTITY_ID

    @override
    def get_player_id(self) -> int:
        """Вернуть id сущности игрока.

        Returns:
            int: id игрока или ``NoValue.NO_ENTITY_ID``, если игрок
                ещё не добавлен.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        return self._player_id

    @override
    def get_space_data(self, space_id: int, key: str) -> str | None:
        """Вернуть значение Space Data по ключу.

        Args:
            space_id: Идентификатор пространства.
            key: Ключ Space Data.

        Returns:
            str | None: Значение по ключу или ``None``, если ключ
                отсутствует.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        return self._space_data.get(space_id, {}).get(key)

    @override
    def set_space_data(
        self,
        space_id: int,
        key: str,
        value: str,
    ) -> None:
        """Установить значение Space Data.

        Args:
            space_id: Идентификатор пространства.
            key: Ключ Space Data.
            value: Значение.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        self._space_data.setdefault(space_id, {})[key] = value

    @override
    def delete_space_data(self, space_id: int, key: str) -> None:
        """Удалить значение Space Data.

        Если пространство или ключ отсутствуют — ничего не происходит.

        Args:
            space_id: Идентификатор пространства.
            key: Ключ Space Data.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        space = self._space_data.get(space_id)
        if space is None:
            return

        _ = space.pop(key, None)

    @override
    def __str__(self) -> str:
        return f"{self.__class__.__name__}()"


@dataclass
class QueueCallbackItem:
    """Элемент очереди вызовов между сетевым и игровым трэдами.

    Хранит колбэк и его аргументы, чтобы выполнить вызов в целевом трэде.

    Attributes:
        callback: Функция (или метод), которую нужно вызвать.
        args: Позиционные аргументы для вызова callback.

    """

    callback: Callable[..., None]
    args: tuple[Any, ...]  # pyright: ignore[reportExplicitAny]


class ThreadedGameLayer(IGameLayer):
    """Реализация игрового слоя в отдельном трэде.

    Все методы-колбэки, вызываемые из сетевого трэда, лишь кладут задачу
    в очередь; фактическая обработка происходит в игровом трэде через
    :meth:`sync_layers`.
    """

    def __init__(
        self,
        entity_cls_by_name: dict[str, type[ClientGameEntity]],
        queue: Queue[QueueCallbackItem],
        game_events_cbs: IGameLayerEvents | None = None,
    ) -> None:
        """Конструктор игрового слоя.

        Args:
            entity_cls_by_name: Классы сущностей по их именам (используются
                при создании сущностей по сообщениям от сервера).
            queue: Очередь вызовов, выполняемых в игровом трэде.
            game_events_cbs: объекс с колбэками под события игры.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        self._entity_cls_by_name: dict[str, type[ClientGameEntity]] = entity_cls_by_name
        self._game_state: GameState = GameState()
        self._queue: Queue[QueueCallbackItem] = queue

        self._net_layer: INetLayer | None = None

        self._game_events_cbs: IGameLayerEvents | None = game_events_cbs

    def _get_net_layer(self) -> INetLayer:
        """Вернуть сетевой слой, связанный с этим игровым слоем.

        Returns:
            INetLayer: Экземпляр сетевого слоя.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        assert self._net_layer is not None
        return self._net_layer

    def set_net_layer(self, net_layer: INetLayer) -> None:
        """Установить сетевой слой, связанный с этим игровым слоем.

        Args:
            net_layer: Экземпляр сетевого слоя.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        self._net_layer = net_layer

    def _call_in_game_thread(
        self,
        callback: Callable[..., None],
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
        logger.debug("[%s] %s", self, devonly.func_args_values())
        item = QueueCallbackItem(callback, args)
        try:
            self._queue.put_nowait(item)
        except queue.Full as err:
            logger.exception("%s: %s", self, devonly.func_args_values())
            # TODO(burov_alexey@mail.ru): [2022-11-22 11:24]
            # Пока заваливать приложение, чтобы на отладке поймать подобную проблему
            raise SystemExit from err

    def get_game_state(self) -> GameState:  # pyright: ignore[reportImplicitOverride]
        """Вернуть состояние игрового слоя.

        Returns:
            GameState: Текущее состояние (сущности, данные игрока,
                Space Data).

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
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
        # logger.debug("[%s] %s", self, devonly.func_args_values())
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
            entity_cls_name: Имя класса сущности (ключ в ``entity_cls_by_name``).
            session_key: Сессионный ключ для сущности-прокси (если это она
                создана).

        """
        logger.debug("%s: %s", self, devonly.func_args_values())
        self._call_in_game_thread(
            self._on_call_entity_created,
            (entity_id, entity_cls_name, session_key),
        )

    @override
    def _on_call_entity_created(
        self, entity_id: int, entity_cls_name: str, session_key: int | None
    ) -> None:
        """Создать сущность и добавить её в состояние (в игровом трэде).

        Args:
            entity_id: Идентификатор созданной сущности.
            entity_cls_name: Имя класса сущности.
            session_key: Сессионный ключ для сущности-прокси (если она создана).

        """
        logger.debug("%s: %s", self, devonly.func_args_values())

        e_cls: type[ClientGameEntity] = self._entity_cls_by_name[entity_cls_name]
        is_player = session_key is not None
        entity = e_cls(entity_id, is_player, self._get_net_layer())

        self._game_state.add_entity(entity)

        if session_key is not None:
            self._game_state.set_session_key(session_key)

    # *** Сущность уничтожена ***
    @override
    def call_entity_destroyed(self, entity_id: int) -> None:
        """Сущность уничтожена (вызов в сетевом трэде).

        Метод потокобезопасен: задача кладётся в очередь игрового трэда.

        Args:
            entity_id: Идентификатор уничтоженной сущности.

        """
        logger.debug("%s: %s", self, devonly.func_args_values())
        self._call_in_game_thread(self._on_call_entity_destroyed, (entity_id,))

    @override
    def _on_call_entity_destroyed(self, entity_id: int) -> None:
        """Удалить сущность из состояния (вызов в игровом трэде).

        Args:
            entity_id: Идентификатор уничтоженной сущности.

        Raises:
            KeyError: Если сущность с таким id не зарегистрирована.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        entity = self._game_state.get_entity(entity_id)
        entity.__on_destroy__()

    # *** Вызов метода сущности ***

    @override
    def call_entity_method(
        self,
        entity_id: int,
        method_name: str,
        args: tuple[Any, ...],  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Получен вызов удалённого метода (вызов в сетевом трэде).

        Метод потокобезопасен: задача кладётся в очередь игрового трэда.

        Args:
            entity_id: Идентификатор сущности, чей метод вызывается.
            method_name: Имя вызываемого удалённого метода.
            args: Аргументы метода.

        """
        logger.debug("%s: %s", self, devonly.func_args_values())
        self._call_in_game_thread(
            self._on_call_entity_method, (entity_id, method_name, args)
        )

    @override
    def _on_call_entity_method(
        self,
        entity_id: int,
        method_name: str,
        args: tuple[Any, ...],  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Вызвать удалённый метод сущности (вызов в игровом трэде).

        Args:
            entity_id: Идентификатор сущности.
            method_name: Имя вызываемого удалённого метода.
            args: Аргументы метода.

        Raises:
            KeyError: Если сущность с таким id не зарегистрирована.

        """
        logger.debug("%s: %s", self, devonly.func_args_values())
        entity = self._game_state.get_entity(entity_id)
        entity.__on_remote_call__(method_name, args)

    # *** Обновить свойства сущности ***

    @override
    def call_update_entity_properties(
        self,
        entity_id: int,
        properties: dict[str, Any],  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Обновить свойства сущности (вызов в сетевом трэде).

        Метод потокобезопасен: задача кладётся в очередь игрового трэда.

        Args:
            entity_id: Идентификатор сущности.
            properties: Новые значения свойств (имя -> значение).

        """
        logger.debug("%s: %s", self, devonly.func_args_values())
        self._call_in_game_thread(
            self._on_update_entity_properties, (entity_id, properties)
        )

    @override
    def _on_update_entity_properties(
        self,
        entity_id: int,
        properties: dict[str, Any],  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Применить обновление свойств сущности (в игровом трэде).

        Args:
            entity_id: Идентификатор сущности.
            properties: Новые значения свойств (имя -> значение).

        Raises:
            KeyError: Если сущность с таким id не зарегистрирована.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        entity = self._game_state.get_entity(entity_id)
        entity.__on_update_properties__(properties)

    # *** Обновить свойства компонента-атрибута сущности ***

    @override
    def call_update_component_properties(
        self,
        entity_id: int,
        component_name: str,
        properties: dict[str, Any],  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Обновить свойства компонента-атрибута сущности (в сетевом трэде).

        Метод потокобезопасен: задача кладётся в очередь игрового трэда.

        Args:
            entity_id: Идентификатор сущности.
            component_name: Имя компонента-атрибута.
            properties: Новые значения свойств компонента (имя -> значение).

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        self._call_in_game_thread(
            self._on_update_component_properties,
            (entity_id, component_name, properties),
        )

    @override
    def _on_update_component_properties(
        self,
        entity_id: int,
        component_name: str,
        properties: dict[str, Any],  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Применить обновление свойств компонента (в игровом трэде).

        Args:
            entity_id: Идентификатор сущности.
            component_name: Имя компонента-атрибута.
            properties: Новые значения свойств компонента (имя -> значение).

        Raises:
            KeyError: Если сущность с таким id не зарегистрирована.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        entity = self._game_state.get_entity(entity_id)
        entity.__on_update_component_properties__(component_name, properties)

    # *** Вызов метода компонента-атрибута сущности ***

    @override
    def call_component_method(
        self,
        entity_id: int,
        component_name: str,
        method_name: str,
        args: tuple[Any, ...],  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Получен вызов метода компонента-атрибута (в сетевом трэде).

        Метод потокобезопасен: задача кладётся в очередь игрового трэда.

        Args:
            entity_id: Идентификатор сущности.
            component_name: Имя компонента-атрибута.
            method_name: Имя вызываемого метода компонента.
            args: Аргументы метода.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        self._call_in_game_thread(
            self._on_call_component_method,
            (entity_id, component_name, method_name, args),
        )

    @override
    def _on_call_component_method(
        self,
        entity_id: int,
        component_name: str,
        method_name: str,
        args: tuple[Any, ...],  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Вызвать удалённый метод компонента (в игровом трэде).

        Args:
            entity_id: Идентификатор сущности.
            component_name: Имя компонента-атрибута.
            method_name: Имя вызываемого метода компонента.
            args: Аргументы метода.

        Raises:
            KeyError: Если сущность с таким id не зарегистрирована.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        entity = self._game_state.get_entity(entity_id)
        entity.__on_component_remote_call__(component_name, method_name, args)

    # *** Сообщает, что компонент привязался к сущности ***

    @override
    def call_component_onAttached(self, entity_id: int, component_name: str) -> None:
        """Сообщить, что компонент привязался к сущности (в сетевом трэде).

        Метод потокобезопасен: задача кладётся в очередь игрового трэда.

        Args:
            entity_id: Идентификатор сущности.
            component_name: Имя компонента-атрибута.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        self._call_in_game_thread(
            self._on_call_component_onAttached, (entity_id, component_name)
        )

    @override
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
        logger.debug("[%s] %s", self, devonly.func_args_values())
        entity = self._game_state.get_entity(entity_id)
        entity.__on_component_remote_call__(component_name, "onAttached", (entity,))

    @override
    def call_set_space_data(self, space_id: int, key: str, value: str) -> None:
        """Выставить значение Space Data (в сетевом трэде).

        Метод потокобезопасен: задача кладётся в очередь игрового трэда.

        Args:
            space_id: Идентификатор пространства.
            key: Ключ Space Data.
            value: Значение.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        self._call_in_game_thread(self._on_call_set_space_data, (space_id, key, value))

    @override
    def _on_call_set_space_data(self, space_id: int, key: str, value: str) -> None:
        """Записать значение Space Data (в игровом трэде).

        Args:
            space_id: Идентификатор пространства.
            key: Ключ Space Data.
            value: Значение.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        self._game_state.set_space_data(space_id, key, value)

    @override
    def call_delete_space_data(self, space_id: int, key: str) -> None:
        """Удалить значение Space Data (в сетевом трэде).

        Метод потокобезопасен: задача кладётся в очередь игрового трэда.

        Args:
            space_id: Идентификатор пространства.
            key: Ключ Space Data.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        self._call_in_game_thread(self._on_call_delete_space_data, (space_id, key))

    @override
    def _on_call_delete_space_data(self, space_id: int, key: str) -> None:
        """Удалить значение Space Data (в игровом трэде).

        Args:
            space_id: Идентификатор пространства.
            key: Ключ Space Data.

        Raises:
            KeyError: Если ключ отсутствует (для вызовов от сервера это
                не ожидается — данные не должны повреждаться).

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())
        # От сервера вызовы должны приходить без повреждения данных (т.е.
        # удаление не сущенствующего ключа не возможно)
        self._game_state.delete_space_data(space_id, key)

    @override
    def call_update_space_id(self, space_id: int) -> None:
        """Запросить обновление текущего Space ID (вызов в сетевом трэде).

        Метод потокобезопасен: задача кладётся в очередь игрового трэда.

        Args:
            space_id: Новый идентификатор пространства.

        """
        logger.debug("%s: %s", self, devonly.func_args_values())
        self._call_in_game_thread(self._on_call_update_space_id, (space_id,))

    @override
    def _on_call_update_space_id(self, space_id: int) -> None:
        """Обработать обновление Space ID в игровом трэде.

        Args:
            space_id: Новый идентификатор пространства.

        """
        logger.debug("%s: %s", self, devonly.func_args_values())
        self._game_state.set_space_id(space_id)
        self.on_update_space_id(space_id)

    # *** Ответы на различные действия ***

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
        logger.debug("%s: %s", self, devonly.func_args_values())
        if success:
            self._game_state.set_account_name(account_name, password)

        if self._game_events_cbs is not None:
            self._game_events_cbs.on_login(account_name, password, success, reason)

    @override
    def on_bind_account_email(self, success: bool, reason: str) -> None:
        """Обработать результат привязки email к аккаунту (в игровом трэде).

        Args:
            success: Успешна ли операция.
            reason: Текстовое описание результата.

        """
        logger.debug("%s: %s", self, devonly.func_args_values())

        if self._game_events_cbs is not None:
            self._game_events_cbs.on_bind_account_email(success, reason)

    @override
    def on_relogin(self, success: bool, reason: str) -> None:
        """Обработать результат повторного логина на Baseapp (в игровом трэде).

        Args:
            success: Успешен ли релогин.
            reason: Текстовое описание результата.

        """
        logger.debug("%s: %s", self, devonly.func_args_values())

        if self._game_events_cbs is not None:
            self._game_events_cbs.on_relogin(success, reason)

    @override
    def on_create_account(self, success: bool, data: bytes, reason: str) -> None:
        """Обработать результат создания аккаунта (в игровом трэде).

        Args:
            success: Успешна ли операция.
            data: Данные ответа сервера.
            reason: Текстовое описание результата.

        """
        logger.debug("%s: %s", self, devonly.func_args_values())

        if self._game_events_cbs is not None:
            self._game_events_cbs.on_create_account(success, data, reason)

    @override
    def on_reset_password(self, success: bool, reason: str) -> None:
        """Обработать результат сброса пароля (в игровом трэде).

        Args:
            success: Успешна ли операция.
            reason: Текстовое описание результата.

        """
        logger.debug("%s: %s", self, devonly.func_args_values())

        if self._game_events_cbs is not None:
            self._game_events_cbs.on_reset_password(success, reason)

    @override
    def on_set_new_password(self, success: bool, newpassword: str, reason: str) -> None:
        """Обработать результат установки нового пароля (в игровом трэде).

        Args:
            success: Успешна ли операция.
            newpassword: Новый пароль.
            reason: Текстовое описание результата.

        """
        logger.debug("%s: %s", self, devonly.func_args_values())
        if success:
            self.get_game_state().set_account_name(
                self.get_game_state().get_account_name(), newpassword
            )

        if self._game_events_cbs is not None:
            self._game_events_cbs.on_set_new_password(success, newpassword, reason)

    @override
    def on_update_space_id(self, space_id: int) -> None:
        """Обработать изменение текущего Space ID (в игровом трэде).

        Прокидывает событие в зарегистрированные колбэки игрового слоя.

        Args:
            space_id: Новый идентификатор пространства.

        """
        logger.debug("%s: %s", self, devonly.func_args_values())

        if self._game_events_cbs is not None:
            self._game_events_cbs.on_update_space_id(space_id)
