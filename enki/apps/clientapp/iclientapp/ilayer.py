"""Интерфейсы для коммуникации между разными игровыми слоями.

Инкапсулирует межтредовое взаимодействие.
"""

from __future__ import annotations

import enum
import logging
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any, override

if TYPE_CHECKING:
    from enki.apps.clientapp.iclientapp import IGameState

logger = logging.getLogger(__name__)

__all__ = [
    "ActionEnum",
    "IGameLayer",
    "INetLayer",
    "KBEComponentEnum",
    "TargetEnum",
]


class KBEComponentEnum(enum.Enum):
    """Компонент KBE, к которому относится удалённый вызов.

    Используется сетевым слоем, чтобы определить, на какой серверный
    компонент (CELL или BASE) следует отправить удалённый вызов.
    """

    CELL = enum.auto()
    BASE = enum.auto()


class TargetEnum(enum.Enum):
    """Цель действия в игровом слое.

    Позволяет различать, применяется ли действие к сущности целиком
    или к её компоненту-атрибуту.
    """

    ENTITY = enum.auto()
    COMPONENT = enum.auto()


class ActionEnum(enum.Enum):
    """Тип действия, передаваемого между слоями.

    UPDATE — обновление свойств, REMOTE_CALL — вызов удалённого метода.
    """

    UPDATE = enum.auto()
    REMOTE_CALL = enum.auto()


class _ILayer:
    """Инкапсулирует передачу вызовов между разными слоями приложения.

    Методы этого интерфейса можно вызывать из соседнего слоя,
    который может находиться в соседнем трэде или процессе.

    В данном игровом плагине код чётко разделяется на 1) функционал сетевого
    взаимодействия (сериализация, адреса и порты, подключения) и 2) функционал
    игровой логики (игровые сущности, рендер, UI). Каждый из этих компонентов
    игрового плагина — это слой: сетевой и игровой. Интерфейс взаимодействия
    между слоями определён в этом модуле.

    Взаимодействие между слоями (т.е. все методы обоих слоёв) полностью на
    типах Python.

    Слоёв в запущенной игре всего 2: сетевой и игровой — они синглтоны.

    Принцип следующий: в своём слое берётся ссылка на другой слой. У другого
    слоя вызывается метод, не начинающийся на "_on_". Метод с тем же названием,
    но с приставкой "_on_" вызывается в другом слое. Другой слой может
    находиться в другом потоке, процессе или компьютере — это уже вопрос
    реализации.
    """


class IGameLayerEvents(ABC):
    """События в игровом слое."""

    # *** Ответы на игровые действия ***

    @abstractmethod
    def on_login(
        self,
        account_name: str,
        password: str,
        success: bool,  # noqa: FBT001
        reason: str,
    ) -> None:
        """Ответ на попытку подключения.

        :param account_name: Имя аккаунта.
        :param password: Пароль.
        :param success: Признак успешности операции.
        :param reason: Текстовое описание причины/ошибки.
        """

    @abstractmethod
    def on_create_account(
        self,
        success: bool,  # noqa: FBT001
        data: bytes,
        reason: str,
    ) -> None:
        """Ответ на создание аккаунта.

        :param success: Признак успешности операции.
        :param data: Дополнительные данные ответа.
        :param reason: Текстовое описание причины/ошибки.
        """

    @abstractmethod
    def on_relogin(
        self,
        success: bool,  # noqa: FBT001
        reason: str,
    ) -> None:
        """Ответ на повторный логин на Baseapp.

        :param success: Признак успешности операции.
        :param reason: Текстовое описание причины/ошибки.
        """

    @abstractmethod
    def on_reset_password(
        self,
        success: bool,  # noqa: FBT001
        reason: str,
    ) -> None:
        """Ответ на сброс пароля.

        :param success: Признак успешности операции.
        :param reason: Текстовое описание причины/ошибки.
        """

    @abstractmethod
    def on_bind_account_email(
        self,
        success: bool,  # noqa: FBT001
        reason: str,
    ) -> None:
        """Ответ на привязку email к аккаунту.

        :param success: Признак успешности операции.
        :param reason: Текстовое описание причины/ошибки.
        """

    @abstractmethod
    def on_set_new_password(
        self,
        success: bool,  # noqa: FBT001
        newpassword: str,
        reason: str,
    ) -> None:
        """Ответ на выставление нового пароля.

        :param success: Признак успешности операции.
        :param newpassword: Новый пароль.
        :param reason: Текстовое описание причины/ошибки.

        """

    @abstractmethod
    def on_update_space_id(self, space_id: int) -> None:
        """Уведомить игровой слой об изменении текущего Space ID.

        :param space_id: Новый идентификатор пространства.
        """

    @override
    def __str__(self) -> str:
        """Строковое представление слоя."""
        return f"{self.__class__.__name__}()"


class IGameLayer(_ILayer, IGameLayerEvents, ABC):
    """Игровой слой.

    Это взаимодействие из сетевого слоя в игровой.

    Публичные методы (без префикса ``_on_``) вызываются сетевым слоем.
    Парные им методы ``_on_*`` реализуются в игровом слое и выполняют
    фактическую работу в потоке/процессе игрового слоя.
    """

    @abstractmethod
    def get_game_state(self) -> IGameState:
        """Получить состояние игры."""

    # *** Обновить свойства сущности ***

    @abstractmethod
    def call_update_entity_properties(
        self,
        entity_id: int,
        properties: dict[str, Any],  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Запросить обновление свойств сущности из сетевого слоя.

        :param entity_id: Идентификатор сущности.
        :param properties: Словарь обновляемых свойств.
        """

    @abstractmethod
    def _on_update_entity_properties(
        self,
        entity_id: int,
        properties: dict[str, Any],  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Обработать обновление свойств сущности в игровом слое.

        :param entity_id: Идентификатор сущности.
        :param properties: Словарь обновляемых свойств.
        """

    # *** Обновить свойства компонента-атрибута сущности ***

    @abstractmethod
    def call_update_component_properties(
        self,
        entity_id: int,
        component_name: str,
        properties: dict[str, Any],  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Запросить обновление свойств компонента-атрибута сущности.

        :param entity_id: Идентификатор сущности.
        :param component_name: Имя компонента-атрибута.
        :param properties: Словарь обновляемых свойств компонента.
        """

    @abstractmethod
    def _on_update_component_properties(
        self,
        entity_id: int,
        component_name: str,
        properties: dict[str, Any],  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Обработать обновление свойств компонента в игровом слое.

        :param entity_id: Идентификатор сущности.
        :param component_name: Имя компонента-атрибута.
        :param properties: Словарь обновляемых свойств компонента.
        """

    # *** Вызов метода сущности ***

    @abstractmethod
    def call_entity_method(
        self,
        entity_id: int,
        method_name: str,
        args: tuple[Any, ...],  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Запросить вызов метода сущности.

        :param entity_id: Идентификатор сущности.
        :param method_name: Имя вызываемого метода.
        :param args: Позиционные аргументы вызова.
        """

    @abstractmethod
    def _on_call_entity_method(
        self,
        entity_id: int,
        method_name: str,
        args: tuple[Any, ...],  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Выполнить вызов метода сущности в игровом слое.

        :param entity_id: Идентификатор сущности.
        :param method_name: Имя вызываемого метода.
        :param args: Позиционные аргументы вызова.
        """

    # *** Вызов метода компонента-атрибута сущности ***

    @abstractmethod
    def call_component_method(
        self,
        entity_id: int,
        component_name: str,
        method_name: str,
        args: tuple[Any, ...],  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Запросить вызов метода компонента-атрибута сущности.

        :param entity_id: Идентификатор сущности.
        :param component_name: Имя компонента-атрибута.
        :param method_name: Имя вызываемого метода компонента.
        :param args: Позиционные аргументы вызова.
        """

    @abstractmethod
    def _on_call_component_method(
        self,
        entity_id: int,
        component_name: str,
        method_name: str,
        args: tuple[Any, ...],  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Выполнить вызов метода компонента в игровом слое.

        :param entity_id: Идентификатор сущности.
        :param component_name: Имя компонента-атрибута.
        :param method_name: Имя вызываемого метода компонента.
        :param args: Позиционные аргументы вызова.
        """

    # *** Сущность уничтожена ***

    @abstractmethod
    def call_entity_destroyed(self, entity_id: int) -> None:
        """Уведомить игровой слой об уничтожении сущности.

        :param entity_id: Идентификатор уничтоженной сущности.
        """

    @abstractmethod
    def _on_call_entity_destroyed(self, entity_id: int) -> None:
        """Обработать уничтожение сущности в игровом слое.

        :param entity_id: Идентификатор уничтоженной сущности.
        """

    # *** Сущность создана ***

    @abstractmethod
    def call_entity_created(
        self,
        entity_id: int,
        entity_cls_name: str,
        session_key: int | None = None,
    ) -> None:
        """Уведомить игровой слой о создании сущности.

        :param entity_id: Идентификатор созданной сущности.
        :param entity_cls_name: Имя класса сущности.
        :param session_key: Сессионный ключ для сущности-прокси (если она
            создана).
        """

    @abstractmethod
    def _on_call_entity_created(
        self, entity_id: int, entity_cls_name: str, session_key: int | None
    ) -> None:
        """Обработать создание сущности в игровом слое.

        :param entity_id: Идентификатор созданной сущности.
        :param entity_cls_name: Имя класса сущности.
        :param session_key: Сессионный ключ для сущности-прокси (если она создана).
        """

    # *** Сообщает, что компонент привязался к сущности ***

    @abstractmethod
    def call_component_onAttached(  # noqa: N802
        self, entity_id: int, component_name: str
    ) -> None:
        """Уведомить игровой слой о привязке компонента к сущности.

        :param entity_id: Идентификатор сущности.
        :param component_name: Имя привязанного компонента-атрибута.
        """

    @abstractmethod
    def _on_call_component_onAttached(  # noqa: N802
        self, entity_id: int, component_name: str
    ) -> None:
        """Обработать привязку компонента к сущности в игровом слое.

        :param entity_id: Идентификатор сущности.
        :param component_name: Имя привязанного компонента-атрибута.
        """

    @abstractmethod
    def call_set_space_data(self, space_id: int, key: str, value: str) -> None:
        """Запросить установку значения Space Data.

        :param space_id: Идентификатор пространства.
        :param key: Ключ данных.
        :param value: Устанавливаемое значение.
        """

    @abstractmethod
    def _on_call_set_space_data(self, space_id: int, key: str, value: str) -> None:
        """Обработать установку значения Space Data в игровом слое.

        :param space_id: Идентификатор пространства.
        :param key: Ключ данных.
        :param value: Устанавливаемое значение.
        """

    @abstractmethod
    def call_delete_space_data(self, space_id: int, key: str) -> None:
        """Запросить удаление значения Space Data.

        :param space_id: Идентификатор пространства.
        :param key: Ключ данных.
        """

    @abstractmethod
    def _on_call_delete_space_data(self, space_id: int, key: str) -> None:
        """Обработать удаление значения Space Data в игровом слое.

        :param space_id: Идентификатор пространства.
        :param key: Ключ данных.
        """

    # *** Обновление Space ID ***

    @abstractmethod
    def call_update_space_id(self, space_id: int) -> None:
        """Запросить обновление текущего Space ID.

        :param space_id: Новый идентификатор пространства.
        """

    @abstractmethod
    def _on_call_update_space_id(self, space_id: int) -> None:
        """Обработать обновление Space ID в игровом слое.

        :param space_id: Новый идентификатор пространства.
        """


class INetLayer(_ILayer, ABC):
    """Интерфейс сетевого слоя.

    Слой должен уметь 1) совершать взаимодействие с сервером KBEngine,
    2) уведомлять игровой слой о событиях (через интерфейс IGameLayer).

    Публичные методы (без префикса ``_on_``) вызываются игровым слоем.
    Парные им корутины ``_on_*`` реализуются в сетевом слое и выполняют
    фактическую работу в потоке/процессе сетевого слоя.
    """

    @abstractmethod
    def call_entity_remote_method(
        self,
        entity_cls_name: str,
        entity_id: int,
        kbe_component: KBEComponentEnum,
        method_name: str,
        args: tuple[Any, ...],  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Запросить вызов серверного удалённого метода у сущности.

        :param entity_cls_name: Имя класса сущности.
        :param entity_id: Идентификатор сущности.
        :param kbe_component: Серверный компонент KBE (CELL/BASE).
        :param method_name: Имя удалённого метода.
        :param args: Позиционные аргументы вызова.
        """

    @abstractmethod
    async def _on_call_entity_remote_method(
        self,
        entity_cls_name: str,
        entity_id: int,
        kbe_component: KBEComponentEnum,
        method_name: str,
        args: tuple[Any, ...],  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Выполнить вызов удалённого метода сущности в сетевом слое.

        :param entity_cls_name: Имя класса сущности.
        :param entity_id: Идентификатор сущности.
        :param kbe_component: Серверный компонент KBE (CELL/BASE).
        :param method_name: Имя удалённого метода.
        :param args: Позиционные аргументы вызова.
        """

    @abstractmethod
    def call_component_remote_method(  # noqa: PLR0913
        self,
        entity_cls_name: str,
        entity_id: int,
        kbe_component: KBEComponentEnum,
        owner_attr_name: str,
        method_name: str,
        args: tuple[Any, ...],  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Запросить вызов серверного удалённого метода у компонента сущности.

        :param entity_cls_name: Имя класса сущности.
        :param entity_id: Идентификатор сущности.
        :param kbe_component: Серверный компонент KBE (CELL/BASE).
        :param owner_attr_name: Имя компонента-атрибута, которому принадлежит метод.
        :param method_name: Имя удалённого метода.
        :param args: Позиционные аргументы вызова.
        """

    @abstractmethod
    async def _on_call_component_remote_method(  # noqa: PLR0913
        self,
        entity_cls_name: str,
        entity_id: int,
        kbe_component: KBEComponentEnum,
        owner_attr_name: str,
        method_name: str,
        args: tuple[Any, ...],  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Выполнить вызов удалённого метода компонента в сетевом слое.

        :param entity_cls_name: Имя класса сущности.
        :param entity_id: Идентификатор сущности.
        :param kbe_component: Серверный компонент KBE (CELL/BASE).
        :param owner_attr_name: Имя компонента-атрибута, которому принадлежит метод.
        :param method_name: Имя удалённого метода.
        :param args: Позиционные аргументы вызова.
        """

    @abstractmethod
    def call_login(self, username: str, password: str) -> None:
        """Запросить логин на игровом сервере.

        Ответ будет в :meth:`IGameLayer.on_login`.

        :param username: Имя пользователя.
        :param password: Пароль.
        """

    @abstractmethod
    async def _on_call_login(self, username: str, password: str) -> None:
        """Выполнить логин в сетевом слое.

        :param username: Имя пользователя.
        :param password: Пароль.
        """

    @abstractmethod
    def call_relogin(self, username: str, password: str) -> None:
        """Запросить повторный логин на Baseapp.

        Используется после разрыва соединения, чтобы восстановить связь с
        сервером без прохождения полного логина (``Loginapp::login``).

        Ответ будет в :meth:`IGameLayer.on_relogin`.

        :param username: Имя пользователя.
        :param password: Пароль.
        """

    @abstractmethod
    async def _on_call_relogin(self, username: str, password: str) -> None:
        """Выполнить повторный логин на Baseapp в сетевом слое.

        :param username: Имя пользователя.
        :param password: Пароль.
        """

    @abstractmethod
    def call_create_account(self, username: str, password: str) -> None:
        """Запросить создание аккаунта.

        Ответ будет в :meth:`IGameLayer.on_create_account`.

        :param username: Имя пользователя.
        :param password: Пароль.
        """

    @abstractmethod
    async def _on_call_create_account(self, username: str, password: str) -> None:
        """Выполнить создание аккаунта в сетевом слое.

        :param username: Имя пользователя.
        :param password: Пароль.
        """

    @abstractmethod
    def call_reset_password(self, username: str) -> None:
        """Запросить сброс пароля.

        Ответ будет в :meth:`IGameLayer.on_reset_password`.

        :param username: Имя пользователя.
        """

    @abstractmethod
    async def _on_call_reset_password(self, username: str) -> None:
        """Выполнить сброс пароля в сетевом слое.

        :param username: Имя пользователя.
        """

    @abstractmethod
    def call_bind_account_email(
        self, entity_id: int, password: str, email: str
    ) -> None:
        """Запросить привязку email к аккаунту.

        Ответ будет в :meth:`IGameLayer.on_bind_account_email`.

        :param entity_id: Идентификатор сущности аккаунта.
        :param password: Пароль.
        :param email: Привязываемый email.
        """

    @abstractmethod
    async def _on_call_bind_account_email(
        self, entity_id: int, password: str, email: str
    ) -> None:
        """Выполнить привязку email в сетевом слое.

        :param entity_id: Идентификатор сущности аккаунта.
        :param password: Пароль.
        :param email: Привязываемый email.
        """

    @abstractmethod
    def call_set_new_password(
        self, entity_id: int, oldpassword: str, newpassword: str
    ) -> None:
        """Запросить установку нового пароля.

        Ответ будет в :meth:`IGameLayer.on_set_new_password`.

        :param entity_id: Идентификатор сущности аккаунта.
        :param oldpassword: Текущий пароль.
        :param newpassword: Новый пароль.
        """

    @abstractmethod
    async def _on_call_set_new_password(
        self, entity_id: int, oldpassword: str, newpassword: str
    ) -> None:
        """Выполнить установку нового пароля в сетевом слое.

        :param entity_id: Идентификатор сущности аккаунта.
        :param oldpassword: Текущий пароль.
        :param newpassword: Новый пароль.
        """

    @override
    def __str__(self) -> str:
        """Строковое представление слоя."""
        return f"{self.__class__.__name__}()"
