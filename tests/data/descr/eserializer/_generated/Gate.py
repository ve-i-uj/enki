"""Generated module represents the entity "Gate" of the file entities.xml"""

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


class _GateBaseRPCSerializer(EntityBaseRPCSerializer):
    """Serialize a remote call to the entity on a BaseApp."""


class _GateCellRPCSerializer(EntityCellRPCSerializer):
    """Serialize a remote call to the entity on a CellApp."""


class GateRPCSerializer(IEntityRPCSerializer):
    """The serializer RPC of the "Gate" entity."""

    ENTITY_CLS_ID: ClassVar[int] = 7

    def __init__(self) -> None:
        super().__init__()
        self._cell: _GateCellRPCSerializer = _GateCellRPCSerializer()
        self._base: _GateBaseRPCSerializer = _GateBaseRPCSerializer()


        self._components: dict[str, IEntityComponentRPCSerializer] = {
        }

    @override
    def get_component_by_name(self, name: str) -> IEntityComponentRPCSerializer:
        return self._components[name]

    @property
    @override
    def cell(self) -> _GateCellRPCSerializer:
        return self._cell

    @property
    @override
    def base(self) -> _GateBaseRPCSerializer:
        return self._base
