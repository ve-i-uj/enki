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
    INetLayer,
    KBEComponentEnum,
    TargetEnum,
)

__all__ = [  # noqa: RUF022
    # igamestate
    "IGameState",
    # ikbeapi
    "IKBEClientEntity",
    "IKBEClientEntityComponent",
    "IKBEClientKBEngineModule",
    # ilayer
    "KBEComponentEnum",
    "TargetEnum",
    "ActionEnum",
    "IGameLayer",
    "INetLayer",
]
