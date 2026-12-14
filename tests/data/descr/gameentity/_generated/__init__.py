"""Generated base classes of entities of the file entities.xml"""

from typing import Type

from enki.apps.clientapp.gamelayer.gameentity import ClientGameEntity

from .Account import AccountBase
from .Avatar import AvatarBase
from .components.Test import TestBase
from .components.TestNoBase import TestNoBaseBase
from .Monster import MonsterBase
from .NPC import NPCBase
from .Gate import GateBase


GAME_ENTITY_BY_TYPE_NAME: dict[str, Type[ClientGameEntity]] = {
    'AccountBase': AccountBase,
    'AvatarBase': AvatarBase,
    'MonsterBase': MonsterBase,
    'NPCBase': NPCBase,
    'GateBase': GateBase,
}

__all__ = [
    'GAME_ENTITY_BY_TYPE_NAME',
    'AccountBase',
    'AvatarBase',
    'TestBase',
    'TestNoBaseBase',
    'MonsterBase',
    'NPCBase',
    'GateBase',
]
