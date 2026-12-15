"""Интерфейсы клиентского приложения KBEngine.

Пакет содержит интерфейсы, описывающие взаимодействие между слоями
приложения (сетевым и игровым) и официальный API KBEngine.
"""

from .igamestate import IGameState
from .ikbeapi import (
    IKBEClientEntity,
    IKBEClientEntityComponent,
    IKBEClientKBEngineModule,
)
from .ilayer import (
    ActionEnum,
    IGameLayer,
    IGameLayerEvents,
    INetLayer,
    KBEComponentEnum,
    TargetEnum,
)

__all__ = [
    "ActionEnum",
    "IGameLayer",
    "IGameLayerEvents",
    "IGameState",
    "IKBEClientEntity",
    "IKBEClientEntityComponent",
    "IKBEClientKBEngineModule",
    "INetLayer",
    "KBEComponentEnum",
    "TargetEnum",
]
