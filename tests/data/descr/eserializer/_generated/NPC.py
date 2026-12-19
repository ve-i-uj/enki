"""Generated module represents the entity "NPC" of the file entities.xml"""

from __future__ import annotations

import io
import logging
from typing import ClassVar, Optional, override

from enki import msgspec
from enki.apps.clientapp.netlayer.entity_sub_system.ientity_rpc_serializer import (
    EntityBaseRPCSerializer,
    EntityCellRPCSerializer,
    IEntityComponentRPCSerializer,
    IEntityRPCSerializer,
)
from enki.kbeenum import ComponentType
from enki.kbetype import *
from enki.misc import devonly
from enki.msg.message import Message
from enki.novalue import NoValue


from ...deftype import *

logger = logging.getLogger(__name__)


class _NPCBaseRPCSerializer(EntityBaseRPCSerializer):
    """Serialize a remote call to the entity on a BaseApp."""


class _NPCCellRPCSerializer(EntityCellRPCSerializer):
    """Serialize a remote call to the entity on a CellApp."""


class NPCRPCSerializer(IEntityRPCSerializer):
    """The serializer RPC of the "NPC" entity."""

    ENTITY_CLS_ID: ClassVar[int] = 6

    def __init__(self) -> None:
        super().__init__()
        self._cell: _NPCCellRPCSerializer = _NPCCellRPCSerializer()
        self._base: _NPCBaseRPCSerializer = _NPCBaseRPCSerializer()


        self._components: dict[str, IEntityComponentRPCSerializer] = {
        }

    @override
    def get_component_by_name(self, name: str) -> IEntityComponentRPCSerializer:
        return self._components[name]

    @property
    @override
    def cell(self) -> _NPCCellRPCSerializer:
        return self._cell

    @property
    @override
    def base(self) -> _NPCBaseRPCSerializer:
        return self._base
