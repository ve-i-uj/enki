"""Generated module represents the entity "Account" of the file entities.xml"""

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


class _AccountBaseRPCSerializer(EntityBaseRPCSerializer):
    """Serialize a remote call to the entity on a BaseApp."""

    def reqAvatarList(self,
                      entity_id: KBEEntityId) -> Message:
        logger.debug("[%s] %s", self, devonly.func_args_values())
        io_obj = io.BytesIO()
        _ = io_obj.write(ENTITY_ID.encode(entity_id))
        _ = io_obj.write(UINT16.encode(KBEUInt16(NoValue.NO_COMPONENT_PROPERTY_ID)))
        _ = io_obj.write(ENTITY_METHOD_UID.encode(KBEUInt16(10001)))

        msg = Message(
            msg_id=msgspec.baseapp.onRemoteMethodCall.id,
            name=msgspec.baseapp.onRemoteMethodCall.name,
            comp=ComponentType.BASEAPP,
            values=(KBERowByteData(io_obj.getbuffer().tobytes()),),
        )
        return msg

    def reqCreateAvatar(self,
                        entity_id: KBEEntityId,
                        uint8_0: KBEUInt8,
                        unicode_1: KBEUnicode) -> Message:
        logger.debug("[%s] %s", self, devonly.func_args_values())
        io_obj = io.BytesIO()
        _ = io_obj.write(ENTITY_ID.encode(entity_id))
        _ = io_obj.write(UINT16.encode(KBEUInt16(NoValue.NO_COMPONENT_PROPERTY_ID)))
        _ = io_obj.write(ENTITY_METHOD_UID.encode(KBEUInt16(10002)))

        _ = io_obj.write(UINT8.encode(uint8_0))
        _ = io_obj.write(UNICODE.encode(unicode_1))

        msg = Message(
            msg_id=msgspec.baseapp.onRemoteMethodCall.id,
            name=msgspec.baseapp.onRemoteMethodCall.name,
            comp=ComponentType.BASEAPP,
            values=(KBERowByteData(io_obj.getbuffer().tobytes()),),
        )
        return msg

    def reqRemoveAvatar(self,
                        entity_id: KBEEntityId,
                        unicode_0: KBEUnicode) -> Message:
        logger.debug("[%s] %s", self, devonly.func_args_values())
        io_obj = io.BytesIO()
        _ = io_obj.write(ENTITY_ID.encode(entity_id))
        _ = io_obj.write(UINT16.encode(KBEUInt16(NoValue.NO_COMPONENT_PROPERTY_ID)))
        _ = io_obj.write(ENTITY_METHOD_UID.encode(KBEUInt16(1)))

        _ = io_obj.write(UNICODE.encode(unicode_0))

        msg = Message(
            msg_id=msgspec.baseapp.onRemoteMethodCall.id,
            name=msgspec.baseapp.onRemoteMethodCall.name,
            comp=ComponentType.BASEAPP,
            values=(KBERowByteData(io_obj.getbuffer().tobytes()),),
        )
        return msg

    def reqRemoveAvatarDBID(self,
                            entity_id: KBEEntityId,
                            uint64_0: KBEUInt64) -> Message:
        logger.debug("[%s] %s", self, devonly.func_args_values())
        io_obj = io.BytesIO()
        _ = io_obj.write(ENTITY_ID.encode(entity_id))
        _ = io_obj.write(UINT16.encode(KBEUInt16(NoValue.NO_COMPONENT_PROPERTY_ID)))
        _ = io_obj.write(ENTITY_METHOD_UID.encode(KBEUInt16(2)))

        _ = io_obj.write(UINT64.encode(uint64_0))

        msg = Message(
            msg_id=msgspec.baseapp.onRemoteMethodCall.id,
            name=msgspec.baseapp.onRemoteMethodCall.name,
            comp=ComponentType.BASEAPP,
            values=(KBERowByteData(io_obj.getbuffer().tobytes()),),
        )
        return msg

    def selectAvatarGame(self,
                         entity_id: KBEEntityId,
                         uint64_0: KBEUInt64) -> Message:
        logger.debug("[%s] %s", self, devonly.func_args_values())
        io_obj = io.BytesIO()
        _ = io_obj.write(ENTITY_ID.encode(entity_id))
        _ = io_obj.write(UINT16.encode(KBEUInt16(NoValue.NO_COMPONENT_PROPERTY_ID)))
        _ = io_obj.write(ENTITY_METHOD_UID.encode(KBEUInt16(10004)))

        _ = io_obj.write(UINT64.encode(uint64_0))

        msg = Message(
            msg_id=msgspec.baseapp.onRemoteMethodCall.id,
            name=msgspec.baseapp.onRemoteMethodCall.name,
            comp=ComponentType.BASEAPP,
            values=(KBERowByteData(io_obj.getbuffer().tobytes()),),
        )
        return msg


class _AccountCellRPCSerializer(EntityCellRPCSerializer):
    """Serialize a remote call to the entity on a CellApp."""


class AccountRPCSerializer(IEntityRPCSerializer):
    """The serializer RPC of the "Account" entity."""

    ENTITY_CLS_ID: ClassVar[int] = 1

    def __init__(self) -> None:
        super().__init__()
        self._cell: _AccountCellRPCSerializer = _AccountCellRPCSerializer()
        self._base: _AccountBaseRPCSerializer = _AccountBaseRPCSerializer()


        self._components: dict[str, IEntityComponentRPCSerializer] = {
        }

    @override
    def get_component_by_name(self, name: str) -> IEntityComponentRPCSerializer:
        return self._components[name]

    @property
    @override
    def cell(self) -> _AccountCellRPCSerializer:
        return self._cell

    @property
    @override
    def base(self) -> _AccountBaseRPCSerializer:
        return self._base
