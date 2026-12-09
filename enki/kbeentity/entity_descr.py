"""Classes to describe generated code."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from functools import cached_property
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from enki.kbeenum import DistributionFlag
    from enki.kbetype import IKBETypeDecoder

logger = logging.getLogger(__name__)


@dataclass
class PropertyDesc:
    """Описание свойства сущности.

    Содержит метаданные, необходимые для генерации кода и
    сериализации/десериализации свойства.
    """

    uid: int  # unique identifier of the property
    """Уникальный идентификатор свойства."""

    name: str  # name of the property
    """Имя свойства."""

    decoder: type[IKBETypeDecoder[Any]]  # decoder / encoder
    """Класс декодера/энкодера свойства."""

    distribution_flag: DistributionFlag
    """Флаг распространения (distribution flag) свойства."""

    alias_id: int  # see aliasEntityID in kbengine.xml
    """Alias id свойства (см. aliasEntityID в kbengine.xml)."""

    component_type_name: str  # When code generating this value calculates
    """Имя типа компонента; вычисляется при генерации кода."""


@dataclass
class MethodDesc:
    """Описание метода сущности.

    Содержит метаданные, необходимые для генерации кода и
    сериализации/десериализации аргументов метода.
    """

    uid: int  # the unique identifier of the method
    """Уникальный идентификатор метода."""

    alias_id: int
    """Alias id метода (для оптимизированных вызовов)."""

    name: str
    """Имя метода."""

    decoders: list[type[IKBETypeDecoder[Any]]]
    """Список декодеров/энкодеров аргументов метода."""


@dataclass
class EntityDesc:
    """Описание методов и полей сущности и как их декодировать."""

    name: str
    """Имя сущности."""

    uid: int
    """Уникальный идентификатор сущности."""

    property_desc_by_id: dict[int, PropertyDesc]
    """Описания свойств по их uid."""

    client_methods: dict[int, MethodDesc]
    """Клиентские методы по их uid."""

    base_methods: dict[int, MethodDesc]
    """Методы base-части по их uid."""

    cell_methods: dict[int, MethodDesc]
    """Методы cell-части по их uid."""

    @cached_property
    def is_optimized_cl_method_uid(self) -> bool:
        """Используются ли оптимизированные uid для клиентских методов.

        :return: True, если хотя бы у одного клиентского метода ``alias_id != -1``.
        """
        return any(m.alias_id != -1 for m in self.client_methods.values())

    @cached_property
    def property_desc_by_name(self) -> dict[str, PropertyDesc]:
        """Описания свойств по их имени.

        :return: Словарь ``{имя свойства: описание}``.
        """
        return {pd.name: pd for pd in self.property_desc_by_id.values()}

    @cached_property
    def component_names(self) -> set[str]:
        """Множество имён компонентов, используемых в свойствах сущности.

        :return: Множество непустых ``component_type_name``.
        """
        return {
            prop_desc.name
            for prop_desc in self.property_desc_by_id.values()
            if prop_desc.component_type_name
        }

    @cached_property
    def property_desc_by_uid(self) -> dict[int, PropertyDesc]:
        """Описания свойств по их uid.

        :return: Словарь ``{uid свойства: описание}``.
        """
        return {pd.uid: pd for pd in self.property_desc_by_id.values()}


NO_ENTITY = EntityDesc("no entity", 0, {}, {}, {}, {})
"""Заглушка-описание, используемая, когда сущность отсутствует."""
