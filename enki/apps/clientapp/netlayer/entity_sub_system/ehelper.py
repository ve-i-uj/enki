"""Помогает находить описания, типы, id и т.д. сущностей."""

from __future__ import annotations

import collections
import logging
from typing import TYPE_CHECKING, override

from enki.misc import devonly
from enki.novalue import NoValue

if TYPE_CHECKING:
    from enki import default_kbenginexml
    from enki.default_kbenginexml import root
    from enki.kbeentity.entity_descr import EntityDesc
    from enki.msg.message import Message

    from .ientity_rpc_serializer import IEntityRPCSerializer

logger = logging.getLogger(__name__)

__all__ = [
    "EntityHelper",
]


class _EnityIdByAliasId:
    """Хранит соответствие alias_id -> entity_id.

    alias_id — это порядковый номер сущности в списке инициализированных
    сущностей. При удалении сущности из мира (onEntityLeaveWorld) список
    сдвигается, поэтому alias_id переиспользуются.
    """

    def __init__(self) -> None:
        self._initialized_entity_ids: list[int] = []

    def get_by(self, alias_id: int) -> int:
        """Получить идентификатор сущности по alias_id.

        Значение alias_id - это порядок вызова onCreatedProxies и сдвиг
        всех сущностей на -1 при onEntityLeaveWorld (т.е. из списка элемент
        удаляется). Player сущности (прокси) в алиасы не добавляются, т.к.
        сервер выделяет им id меньше 256 и идентификатор сущности умещается
        в один байт.

        :param alias_id: Порядковый номер сущности в списке инициализированных.
        :return: Идентификатор сущности.
        """
        return self._initialized_entity_ids[alias_id]

    def add_new(self, entity_id: int) -> None:
        """Добавить идентификатор сущности в список инициализированных.

        :param entity_id: Идентификатор добавляемой сущности.
        """
        self._initialized_entity_ids.append(entity_id)

    def delete(self, entity_id: int) -> None:
        """Удалить идентификатор сущности из списка инициализированных.

        Если идентификатора в списке нет, выводится предупреждение в лог
        и ничего не происходит.

        :param entity_id: Идентификатор удаляемой сущности.
        """
        if entity_id not in self._initialized_entity_ids:
            logger.warning('There is no entity id "%s"', entity_id)
            return
        self._initialized_entity_ids.remove(entity_id)

    def is_full(self) -> bool:
        """Проверить, исчерпан ли лимит alias_id (больше 255 сущностей).

        :return: True, если количество инициализированных сущностей > 255.
        """
        return len(self._initialized_entity_ids) > 255

    def is_empty(self) -> bool:
        """Проверить, пуст ли список инициализированных сущностей.

        :return: True, если список пуст.
        """
        return not self._initialized_entity_ids


class EntityHelper:
    """Помогает находить описания, типы, id и т.д. сущностей."""

    def __init__(
        self,
        entity_desc_by_uid: dict[int, EntityDesc],
        entity_rpc_serializer: dict[str, type[IEntityRPCSerializer]],
        kbenginexml: default_kbenginexml.root,
    ) -> None:
        """Инициализировать помощник.

        :param entity_desc_by_uid: Описания сущностей по их uid.
        :param entity_rpc_serializer: Сериализаторы rpc сущностей по uid.
        :param kbenginexml: Конфигурация KBEngine (xml), полученная при генерации.
        """
        self._entity_desc_by_uid: dict[int, EntityDesc] = entity_desc_by_uid
        self._entity_desc_by_name: dict[str, EntityDesc] = {
            d.name: d for d in entity_desc_by_uid.values()
        }

        self._entity_rpc_serializer: dict[str, type[IEntityRPCSerializer]] = (
            entity_rpc_serializer
        )

        self._entity_id_by_alias_id: _EnityIdByAliasId = _EnityIdByAliasId()

        self._pending_msgs_by_entity_id: dict[int, list[Message]] = (
            collections.defaultdict(list)
        )

        self._cls_name_by_entity_id: dict[int, str] = {}

        self._player_id: int = NoValue.NO_ENTITY_ID

        self._kbenginexml: root = kbenginexml

    def get_rpc_serializer(self, entity_type_name: str) -> type[IEntityRPCSerializer]:
        """Вернуть класс сериализатора RPC для типа сущности.

        :param entity_type_name: Имя типа (класса) сущности.
        :return: Класс сериализатора RPC сущности.
        """
        return self._entity_rpc_serializer[entity_type_name]

    def get_entity_descr_by_eid(self, entity_id: int) -> EntityDesc:
        """Вернуть описание сущности по её id.

        :param entity_id: Идентификатор сущности.
        :return: Описание сущности.
        """
        cls_name = self.get_entity_cls_name_by_eid(entity_id)
        assert cls_name is not None
        return self.get_entity_descr_by_cls_name(cls_name)

    def get_entity_cls_name_by_eid(self, entity_id: int) -> str | None:
        """Связывание id и типа сущности происходит только в момент создания.

        Поэтому нужно запоминать, какой id соответствует какому типу.

        :param entity_id: Идентификатор сущности.
        :return: Имя класса сущности или None, если сущность неизвестна.
        """
        return self._cls_name_by_entity_id.get(entity_id)

    def get_entity_descr_by_uid(self, uid: int) -> EntityDesc:
        """Возвращает описание сущности по её уникальному идентификатору.

        Идентификатор задаётся на сервере и на клиенте становится известен
        во время кодогенерации.

        :param uid: Уникальный идентификатор сущности.
        :return: Описание сущности.
        """
        assert self._entity_desc_by_uid.get(uid) is not None
        return self._entity_desc_by_uid[uid]

    def get_entity_descr_by_cls_name(self, name: str) -> EntityDesc:
        """Возвращает описание по имени типа сущности.

        :param name: Имя класса (типа) сущности.
        :return: Описание сущности.
        """
        assert self._entity_desc_by_name.get(name) is not None
        return self._entity_desc_by_name[name]

    def get_kbenginexml(self) -> default_kbenginexml.root:
        """Вернуть конфигурацию KBEngine (xml).

        :return: Корневой элемент конфигурации kbengine.xml.
        """
        return self._kbenginexml

    def can_use_alias_for_ent_id(self) -> bool:
        """Проверить, можно ли использовать alias_id для идентификации сущностей.

        :return: True, если количество инициализированных сущностей
            не превышает 255 и alias_id ещё применимы.
        """
        # Сущностей уже создано больше, чем может вместить один байт (uint8).
        # Оптимизация на id сущностей больше не возможна.
        return not self._entity_id_by_alias_id.is_full()

    def get_entity_id_by(self, alias_id: int) -> int:
        """Вернуть идентификатор сущности по alias_id.

        :param alias_id: Порядковый номер сущности в списке инициализированных.
        :return: Идентификатор сущности.
        """
        return self._entity_id_by_alias_id.get_by(alias_id)

    def on_entity_created(
        self, entity_id: int, entity_cls_name: str, is_player: bool
    ) -> None:
        """Обработать создание сущности.

        Запоминает тип сущности по id, а для не-player сущностей (при
        возможности) добавляет id в список для alias_id. Для player-сущности
        дополнительно сохраняет её id как id игрока.

        :param entity_id: Идентификатор созданной сущности.
        :param entity_cls_name: Имя класса (типа) сущности.
        :param is_player: Является ли сущность игроком (прокси-сущностью).
        """
        logger.debug("%s: %s", self, devonly.func_args_values())
        if is_player:
            self.set_player_id(entity_id)
        if not self.is_player(entity_id) and self.can_use_alias_for_ent_id():
            self._entity_id_by_alias_id.add_new(entity_id)

        self._cls_name_by_entity_id[entity_id] = entity_cls_name

    def on_entity_leave_world(self, entity_id: int) -> None:
        """Обработать уход сущности из мира.

        Удаляет id сущности из списка alias_id.

        :param entity_id: Идентификатор сущности, покинувшей мир.
        """
        self._entity_id_by_alias_id.delete(entity_id)

    def on_entity_destroyed(self, entity_id: int) -> None:
        """Обработать уничтожение сущности.

        Удаляет сохранённое соответствие id -> имя класса.

        :param entity_id: Идентификатор уничтоженной сущности.
        """
        logger.debug("%s: %s", self, devonly.func_args_values())
        del self._cls_name_by_entity_id[entity_id]

    def get_player_id(self) -> int:
        """Вернуть идентификатор сущности игрока.

        :return: Идентификатор player-сущности или NoValue.NO_ENTITY_ID,
            если игрок ещё не создан.
        """
        return self._player_id

    def set_player_id(self, entity_id: int) -> None:
        """Установить идентификатор сущности игрока.

        :param entity_id: Идентификатор player-сущности.
        """
        self._player_id = entity_id

    def is_player(self, entity_id: int) -> bool:
        """Проверить, является ли сущность игроком.

        :param entity_id: Идентификатор проверяемой сущности.
        :return: True, если id совпадает с id игрока.
        """
        return self._player_id == entity_id

    @property
    def is_entitydefAliasID(self) -> bool:  # noqa: N802
        """Признак использования alias_id для entitydef.

        :return: True, если в конфигурации включён entitydefAliasID и
            количество описаний сущностей не превышает 255.
        """
        return (
            self.get_kbenginexml().cellapp.entitydefAliasID
            and len(self._entity_desc_by_uid) <= 255
        )

    @override
    def __str__(self) -> str:
        return f"{self.__class__.__name__}()"
