"""Игровой слой клиентского приложения KBEngine.

Пакет содержит реализацию игрового слоя: игровые сущности и их компоненты,
состояние игрового слоя, официальный API KBEngine (синглтон ``KBEngine``)
и реализацию игрового слоя в отдельном трэде (``ThreadedGameLayer``).
"""

from .gameentity import (
    ClientEntityBaseRemoteCall,
    ClientEntityCellRemoteCall,
    ClientEntityComponentBaseRemoteCall,
    ClientEntityComponentCellRemoteCall,
    ClientGameEntity,
    ClientGameEntityComponent,
    IUpdatableEntity,
    IUpdatableEntityComponent,
)
from .kbengine import KBEngine
from .threaded_game_layer import GameState, QueueCallbackItem, ThreadedGameLayer

__all__ = [
    "ClientEntityBaseRemoteCall",
    "ClientEntityCellRemoteCall",
    "ClientEntityComponentBaseRemoteCall",
    "ClientEntityComponentCellRemoteCall",
    "ClientGameEntity",
    "ClientGameEntityComponent",
    "GameState",
    "IUpdatableEntity",
    "IUpdatableEntityComponent",
    "KBEngine",
    "QueueCallbackItem",
    "ThreadedGameLayer",
]
