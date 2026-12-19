"""Фасад для запуска приложения."""

from __future__ import annotations

import asyncio
import logging
import time
from asyncio import AbstractEventLoop
from queue import Queue
from threading import Thread
from typing import TYPE_CHECKING, Literal

from enki import default_kbenginexml, settings

from .gamelayer import (
    ClientGameEntity,
    KBEngine,
    QueueCallbackItem,
    ThreadedGameLayer,
)
from .netlayer import ClientApp, IEntityRPCSerializer, ThreadedNetLayer

if TYPE_CHECKING:
    from enki.apps.clientapp.iclientapp import IGameLayerEvents
    from enki.kbeentity.entity_descr import EntityDesc
    from enki.kbeenum import ClientType, ComponentType
    from enki.net.addr import Addr

logger = logging.getLogger(__name__)

__all__ = [
    "get_is_connected",
    "start",
    "stop",
    "sync_layers",
]


class _AppManager:
    """Менеджер жизненного цикла приложения."""

    def __init__(self) -> None:
        self._client_app: ClientApp | None = None
        self._loop: AbstractEventLoop | None = None
        self._th_game_layer: ThreadedGameLayer | None = None
        self._th_net_layer: ThreadedNetLayer | None = None

        self._net_thread: Thread | None = None

    def start(  # noqa: PLR0913
        self,
        loginapp_addr: Addr,
        client_component_type: Literal[
            ComponentType.CLIENT, ComponentType.BOTS, ComponentType.TOOL
        ],
        client_type: ClientType,
        wait_response_seconds: int,
        game_entities: dict[str, type[ClientGameEntity]],
        entity_descriptions: dict[int, EntityDesc],
        entity_serializers: dict[str, type[IEntityRPCSerializer]],
        kbenginexml_root: default_kbenginexml.root,
        server_tick_period: float = settings.SERVER_TICK_PERIOD,
        game_events_cbs: IGameLayerEvents | None = None,
    ) -> None:
        """Запустить сетевой тред и связать его с игровым тредом.

        Создаёт игровой и сетевой слои, запускает event loop в отдельном
        треде, стартует ``ClientApp`` и инициализирует ``ThreadedNetLayer``.

        Args:
            loginapp_addr: Адрес сервера Loginapp (IP и порт).
            client_component_type: Тип компонента клиента (CLIENT, BOTS или TOOL).
            client_type: Тип клиента.
            wait_response_seconds: Время ожидания ответа от сервера в секундах.
            game_entities: Игровые сущности.
            entity_descriptions: Описания сущностей по их uid.
            entity_serializers: Классы сериализаторов RPC-методов по именам
                сущностей.
            kbenginexml_root: Корневой элемент конфигурации kbengine.xml.
            server_tick_period: Частота отправки сигнала onClientActiveTick
                (в секундах).
            game_events_cbs: объекс с колбэками под события игры.

        """
        logger.info("Spawning event loop in the net thread")

        # Очередь для вызова методов игрового слоя (в игровом трэде) из сетевого
        # слоя/треда.
        queue: Queue[QueueCallbackItem] = Queue()
        game_layer = ThreadedGameLayer(
            game_entities,
            queue,
            game_events_cbs,
        )

        # Сетевой клиент, работающий с сообщениями между клиентов и сервером. Клиент
        # будет запущен в сетевом трэде.
        client_app = ClientApp(
            loginapp_addr=loginapp_addr,
            client_component_type=client_component_type,
            client_type=client_type,
            wait_response_seconds=wait_response_seconds,
            server_tick_period=server_tick_period,
            entity_desc_by_uid=entity_descriptions,
            entity_rpc_serializer=entity_serializers,
            kbenginexml=kbenginexml_root,
        )
        client_app.set_game_layer(game_layer)

        # Запуск Event loop в отдельном треде под ClientApp. Через этот event loop
        # будут идти вызовы в сетевой трэд/слой *из* игрового трэда/слоя.
        loop = asyncio.get_event_loop()
        asyncio.set_event_loop(loop)
        # loop = asyncio.new_event_loop()
        # asyncio.set_event_loop(loop)

        self._net_thread = Thread(target=loop.run_forever, daemon=True)
        self._net_thread.start()

        # Ждём пока клиент запустится в сетевом треде
        future = asyncio.run_coroutine_threadsafe(client_app.start(), loop)
        while not future.done():
            time.sleep(0.1)
        assert future.result().success

        # Сетевому слою нужен ClientApp для свзяи с сервером и event loop, чтобы
        # передавать в сетевой слой вызовы из ирового слоя.
        net_layer = ThreadedNetLayer(
            client_app,
            entity_serializer_cls_by_name=entity_serializers,
            loop=loop,
        )
        net_layer.set_game_layer(game_layer)
        game_layer.set_net_layer(net_layer)

        # После этого "модуль" KBEgnine может быть использован в игре.
        KBEngine.set_game_layer(game_layer)
        KBEngine.set_net_layer(net_layer)

        self._client_app = client_app
        self._loop = loop
        self._th_net_layer = net_layer
        self._th_game_layer = game_layer

        logger.info("ClientApp is ready")

    def stop(self) -> None:
        """Запланировать остановку приложения и event loop.

        Сетевой тред завершится после остановки event loop.
        """
        logger.info("Planning to stop the net thread")
        if self._loop is not None and self._loop.is_running():
            assert self._client_app is not None
            _ = self._loop.call_soon_threadsafe(self._client_app.stop)
            _ = self._loop.call_soon_threadsafe(self._loop.stop)

        if self._net_thread is not None:
            self._net_thread.join()

    def sync_layers(self, time_frame: float = settings.GAME_TICK) -> int:
        """Синхронизировать сетевой и игровой слои.

        Пока функция выполняется, игровые сущности клиента обновляются
        в вызывающем треде.

        Args:
            time_frame: Временной интервал синхронизации (в секундах).

        Returns:
            int: Количество полученных вызовов (callback'ов).

        """
        if self._th_game_layer is None:
            msg = "Игра не инициализирована: игровой слой не установлен"
            logger.error(msg)
            raise RuntimeError(msg)

        count = self._th_game_layer.sync_layers(time_frame)
        if count > 0:
            logger.debug("[enki] Received callbacks count: %s", count)

        return self._th_game_layer.sync_layers(time_frame) + count

    def is_connected(self) -> bool:
        """Проверить, установлено ли соединение с сервером.

        Returns:
            bool: True, если ``ClientApp`` запущен и соединение установлено.

        """
        if self._client_app is None:
            return False

        return self._client_app.is_started


_app_manager = _AppManager()

start = _app_manager.start
stop = _app_manager.stop
sync_layers = _app_manager.sync_layers
get_is_connected = _app_manager.is_connected
