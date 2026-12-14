"""Generated module represents the entity "Account" of the file entities.xml."""

from __future__ import annotations

import logging
from typing import override

from enki.apps.clientapp.gamelayer.gameentity import (
    ClientEntityBaseRemoteCall,
    ClientEntityCellRemoteCall,
    ClientGameEntity,
    ClientGameEntityComponent,
)
from enki.apps.clientapp.iclientapp.ilayer import INetLayer, KBEComponentEnum
from enki.kbetype import *
from enki.misc import devonly

from ...deftype import *

logger = logging.getLogger(__name__)


class _AccountBaseRemoteCall(ClientEntityBaseRemoteCall):
    """Remote call to the BaseApp component of the entity."""

    def __init__(self, entity: AccountBase) -> None:
        super().__init__(entity)

    def reqAvatarList(self) -> None:
        logger.debug("[%s] %s", self, devonly.func_args_values())
        self._entity.__call_remote_method__(
            kbe_component=KBEComponentEnum.BASE,
            method_name="reqAvatarList",
            args=()
        )

    def reqCreateAvatar(self,
                        uint8_0: KBEUInt8,
                        unicode_1: KBEUnicode) -> None:
        logger.debug("[%s] %s", self, devonly.func_args_values())
        self._entity.__call_remote_method__(
            kbe_component=KBEComponentEnum.BASE,
            method_name="reqCreateAvatar",
            args=(uint8_0, unicode_1, )
        )

    def reqRemoveAvatar(self,
                        unicode_0: KBEUnicode) -> None:
        logger.debug("[%s] %s", self, devonly.func_args_values())
        self._entity.__call_remote_method__(
            kbe_component=KBEComponentEnum.BASE,
            method_name="reqRemoveAvatar",
            args=(unicode_0, )
        )

    def reqRemoveAvatarDBID(self,
                            uint64_0: KBEUInt64) -> None:
        logger.debug("[%s] %s", self, devonly.func_args_values())
        self._entity.__call_remote_method__(
            kbe_component=KBEComponentEnum.BASE,
            method_name="reqRemoveAvatarDBID",
            args=(uint64_0, )
        )

    def selectAvatarGame(self,
                         uint64_0: KBEUInt64) -> None:
        logger.debug("[%s] %s", self, devonly.func_args_values())
        self._entity.__call_remote_method__(
            kbe_component=KBEComponentEnum.BASE,
            method_name="selectAvatarGame",
            args=(uint64_0, )
        )


class _AccountCellRemoteCall(ClientEntityCellRemoteCall):
    """Remote call to the CellApp component of the entity."""

    def __init__(self, entity: AccountBase) -> None:
        super().__init__(entity)


class AccountBase(ClientGameEntity):
    CLS_ID: int = 1

    def __init__(self, entity_id: int, is_player: bool, layer: INetLayer) -> None:
        super().__init__(entity_id, is_player, layer)

        self._cell: _AccountCellRemoteCall = _AccountCellRemoteCall(entity=self)
        self._base: _AccountBaseRemoteCall = _AccountBaseRemoteCall(entity=self)
        self._position: Position = Position()
        self._direction: Direction = Direction()
        self._spaceID: KBEUInt32 = KBEUInt32(0)
        self._lastSelCharacter: KBEUInt64 = KBEUInt64(0)

        self._components: dict[str, ClientGameEntityComponent] = {
        }
        self._component_by_owner_attr_id: dict[int, ClientGameEntityComponent] = {
            comp.owner_attr_id: comp for comp in self._components.values()
        }

    @property
    @override
    def cell(self) -> _AccountCellRemoteCall:
        return self._cell

    @property
    @override
    def base(self) -> _AccountBaseRemoteCall:
        return self._base

    @property
    def className(self) -> str:
        return "Account"

    @property
    @override
    def position(self) -> Position:
        return self._position

    def set_position(self, old_value: Position) -> None:
        logger.debug("[%s]  (%s)", self, devonly.func_args_values())

    @property
    @override
    def direction(self) -> Direction:
        return self._direction

    def set_direction(self, old_value: Direction) -> None:
        logger.debug("[%s]  (%s)", self, devonly.func_args_values())

    @property
    def spaceID(self) -> KBEUInt32:
        return self._spaceID

    @property
    def lastSelCharacter(self) -> KBEUInt64:
        return self._lastSelCharacter

    def onCreateAvatarResult(self,
                             uint8_0: KBEUInt8,
                             avatar_infos_1: KBEAvatarInfosFixedDict) -> None:
        logger.debug("[%s]  (%s)", self, devonly.func_args_values())

    def onRemoveAvatar(self,
                       uint64_0: KBEUInt64) -> None:
        logger.debug("[%s]  (%s)", self, devonly.func_args_values())

    def onReqAvatarList(self,
                        avatar_infos_list_0: KBEAvatarInfosListFixedDict) -> None:
        logger.debug("[%s]  (%s)", self, devonly.func_args_values())
