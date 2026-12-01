"""Classes to describe generated code."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from functools import cached_property
from typing import TYPE_CHECKING, Generic, TypeVar

from enki.kbetype.decoders.idecoders import IKBETypeDecoder

if TYPE_CHECKING:
    from enki.kbeenum import DistributionFlag

logger = logging.getLogger(__name__)

_T_IKBETypeDecoder = TypeVar("_T_IKBETypeDecoder", bound=IKBETypeDecoder)


@dataclass
class DataTypeDescr(Generic[_T_IKBETypeDecoder]):
    """Specification of type from the file 'types.xml'.

    Тип может быть каким угодно, поэтому при парсинге в описании сохраняются
    все возможные данные.
    """

    id: int
    """Уникальный идентификатор типа."""

    base_type_name: str
    """Имя базового типа, от которого образован данный тип."""

    name: str
    """Имя типа (может совпадать с базовым, если это не алиас)."""

    # decoder / encoder of kbe type_spec
    decoder: type[_T_IKBETypeDecoder]
    """Класс декодера/энкодера для данного типа."""

    # FIXED_DICT data
    module_name: str | None = None
    """Имя модуля для FIXED_DICT (если применимо)."""

    pairs: tuple[tuple[str, _T_IKBETypeDecoder], ...] | None = None
    """Пары (имя, тип) для FIXED_DICT (если применимо)."""

    # ARRAY data
    of: type[_T_IKBETypeDecoder] | None = None
    """Тип элементов для ARRAY (если применимо)."""

    @property
    def is_alias(self) -> bool:
        """Является ли тип алиасом (имя отличается от базового типа).

        :return: True, если ``name`` не совпадает с ``base_type_name``.
        """
        return self.name != self.base_type_name

    @property
    def is_fixed_dict(self) -> bool:
        """Является ли тип FIXED_DICT.

        :return: True, если заданы ``pairs``.
        """
        return self.pairs is not None

    @property
    def is_array(self) -> bool:
        """Является ли тип ARRAY.

        :return: True, если задан ``of``.
        """
        return self.of is not None

    @property
    def type_name(self) -> str:
        """Вернуть имя типа, пригодное для использования в сгенерированном коде.

        Если имя не задано или начинается с подчёркивания (внутренний тип),
        возвращается имя вида ``<base_type_name>_<id>``.

        :return: Имя типа.
        """
        if not self.name or self.name.startswith("_"):
            # It's an inner defined type
            return f"{self.base_type_name}_{self.id}"
        return self.name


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

    decoder: type[IKBETypeDecoder]  # decoder / encoder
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

    decoders: list[type[IKBETypeDecoder]]
    """Список декодеров/энкодеров аргументов метода."""


@dataclass
class EntityDesc:
    """Описание сущности, полученное при кодогенерации.

    Содержит свойства и методы, разбитые по областям (client/base/cell).
    """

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
