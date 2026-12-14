"""The game logic of the "Avatar" entity."""

from typing import cast, final, override

from enki.apps.clientapp.iclientapp.ilayer import INetLayer
from tests.data import descr

from .components.test import Test
from .components.testnobase import TestNoBase


@final
class Avatar(descr.gameentity.AvatarBase):
    """Клиентский класс аватара."""

    @override
    def __init__(self, entity_id: int, is_player: bool, layer: INetLayer) -> None:
        super().__init__(entity_id, is_player, layer)

        self._component1 = Test(self, owner_attr_id=16)
        self._component2 = Test(self, owner_attr_id=21)
        self._component3 = TestNoBase(self, owner_attr_id=22)

    @property
    @override
    def component1(self) -> Test:
        return cast("Test", self._component1)

    @property
    @override
    def component2(self) -> Test:
        return cast("Test", self._component2)

    @property
    @override
    def component3(self) -> TestNoBase:
        return cast("TestNoBase", self._component3)
