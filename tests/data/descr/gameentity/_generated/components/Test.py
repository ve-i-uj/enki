"""Generated module represents the entity "Test" of the file entities.xml."""

from __future__ import annotations

import logging
from typing import ClassVar, override

from enki.apps.clientapp.gamelayer.gameentity import (
    ClientEntityComponentBaseRemoteCall,
    ClientEntityComponentCellRemoteCall,
    ClientGameEntity,
    ClientGameEntityComponent,
)
from enki.apps.clientapp.iclientapp.ilayer import KBEComponentEnum
from enki.kbetype import *
from enki.misc import devonly

from ....deftype import *

logger = logging.getLogger(__name__)


class _TestBaseRemoteCall(ClientEntityComponentBaseRemoteCall):
    """Remote call to the BaseApp component of the entity."""

    def say(self,
            int32_0: KBEInt32) -> None:
        logger.debug("[%s] %s", self, devonly.func_args_values())
        self._e_component.get_updatable_entity().__call_component_remote_method__(
            kbe_component=KBEComponentEnum.BASE,
            owner_attr_id=self._e_component.get_owner_attr_id(),
            method_name="say",
            args=(int32_0, ),
        )


class _TestCellRemoteCall(ClientEntityComponentCellRemoteCall):
    """Remote call to the CellApp component of the entity."""

    def hello(self,
              int32_0: KBEInt32) -> None:
        logger.debug("[%s] %s", self, devonly.func_args_values())
        self._e_component.get_updatable_entity().__call_component_remote_method__(
            kbe_component=KBEComponentEnum.CELL,
            owner_attr_id=self._e_component.get_owner_attr_id(),
            method_name="hello",
            args=(int32_0, ),
        )


class TestBase(ClientGameEntityComponent):
    CLS_ID: ClassVar[int] = 3

    def __init__(self, entity: ClientGameEntity, owner_attr_id: int) -> None:
        super().__init__(entity, owner_attr_id)

        self._cell: _TestCellRemoteCall = _TestCellRemoteCall(self)
        self._base: _TestBaseRemoteCall = _TestBaseRemoteCall(self)
        self._position: Position = Position()
        self._direction: Direction = Direction()
        self._spaceID: KBEUInt32 = KBEUInt32(0)
        self._own: KBEInt32 = KBEInt32(0)
        self._state: KBEInt32 = KBEInt32(0)

    @property
    @override
    def cell(self) -> _TestCellRemoteCall:
        return self._cell

    @property
    @override
    def base(self) -> _TestBaseRemoteCall:
        return self._base

    @property
    @override
    def className(self) -> str:
        return "Test"

    @property
    def position(self) -> Position:
        return self._position

    def set_position(self, old_value: Position) -> None:
        logger.debug("[%s]  (%s)", self, devonly.func_args_values())

    @property
    def direction(self) -> Direction:
        return self._direction

    def set_direction(self, old_value: Direction) -> None:
        logger.debug("[%s]  (%s)", self, devonly.func_args_values())

    @property
    def spaceID(self) -> KBEUInt32:
        return self._spaceID

    @property
    def own(self) -> KBEInt32:
        return self._own

    @property
    def state(self) -> KBEInt32:
        return self._state

    def set_state(self, old_value: KBEInt32) -> None:
        logger.debug("[%s]  (%s)", self, devonly.func_args_values())

    def helloCB(self,
                int32_0: KBEInt32):
        logger.debug("[%s]  (%s)", self, devonly.func_args_values())
