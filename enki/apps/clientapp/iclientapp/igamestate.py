"""Интерфейс состояния игрового слоя: сущности, данные игрока и Space Data."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from enki.apps.clientapp.iclientapp import IKBEClientEntity

__all__ = [
    "IGameState",
]


class IGameState(ABC):
    """Интерфейс состояния игрового слоя: сущности, данные игрока и Space Data.

    Не является потокобезопасным: предполагается, что доступ к нему
    происходит только из игрового трэда.
    """

    @abstractmethod
    def get_player_id(self) -> int:
        """Вернуть id сущности игрока.

        Returns:
            int: id игрока или ``NoValue.NO_ENTITY_ID``, если игрок
                ещё не добавлен.

        """

    @abstractmethod
    def get_account_name(self) -> str:
        """Вернуть имя аккаунта, использованное при успешном логине.

        Returns:
            str: Имя аккаунта (пустая строка, если логин ещё не выполнен).

        """
        ...

    @abstractmethod
    def get_password(self) -> str:
        """Вернуть пароль, использованный при успешном логине.

        Returns:
            str: Пароль (пустая строка, если логин ещё не выполнен).

        """
        ...

    @abstractmethod
    def set_account_name(self, name: str, password: str) -> None:
        """Сохранить учётные данные после успешного логина.

        Args:
            name: Имя аккаунта.
            password: Пароль.

        """
        ...

    @abstractmethod
    def get_entities(self) -> dict[int, IKBEClientEntity]:
        """Вернуть копию словаря всех известных сущностей.

        Returns:
            dict[int, IKBEClientEntity]: Отображение id сущности -> сущность.

        """
        ...

    @abstractmethod
    def get_entity(self, entity_id: int) -> IKBEClientEntity:
        """Вернуть сущность по её id.

        Args:
            entity_id: Идентификатор сущности.

        Returns:
            IKBEClientEntity: Сущность с указанным id.

        Raises:
            KeyError: Если сущность с таким id не зарегистрирована.

        """
        ...

    @abstractmethod
    def get_player(self) -> IKBEClientEntity:
        """Вернуть сущность игрока (player).

        Returns:
            IKBEClientEntity: Сущность игрока.

        Raises:
            KeyError: Если игрок ещё не добавлен (player_id == NO_ENTITY_ID
                или сущность была удалена).

        """
        ...

    @abstractmethod
    def add_entity(self, entity: IKBEClientEntity) -> None:
        """Добавить сущность в состояние.

        Если сущность является игроком (``entity.isPlayer()``), её id
        запоминается как id игрока.

        Args:
            entity: Добавляемая сущность.

        """
        ...

    @abstractmethod
    def get_session_key(self) -> int:
        """Ключ сессии после логина на Baseapp."""
        ...

    @abstractmethod
    def set_session_key(self, session_key: int) -> None:
        """Установить ключ сессии после логина на Baseapp."""
        ...

    @abstractmethod
    def delete_entity(self, entity_id: int) -> None:
        """Удалить сущность из состояния.

        Если удаляется сущность игрока, id игрока сбрасывается в
        ``NoValue.NO_ENTITY_ID``.

        Args:
            entity_id: Идентификатор удаляемой сущности.

        Raises:
            KeyError: Если сущность с таким id не зарегистрирована.

        """
        ...

    @abstractmethod
    def get_space_data(self, space_id: int, key: str) -> str | None:
        """Вернуть значение Space Data по id пространства и ключу.

        Args:
            space_id: Идентификатор пространства.
            key: Ключ данных.

        Returns:
            str | None: Значение или ``None``, если данных нет.

        """
        ...

    @abstractmethod
    def set_space_data(
        self,
        space_id: int,
        key: str,
        value: str,
    ) -> None:
        """Установить значение Space Data.

        Args:
            space_id: Идентификатор пространства.
            key: Ключ данных.
            value: Значение.

        """
        ...

    @abstractmethod
    def delete_space_data(self, space_id: int, key: str) -> None:
        """Удалить значение Space Data по id пространства и ключу.

        Args:
            space_id: Идентификатор пространства.
            key: Ключ данных.

        Raises:
            KeyError: Если данных с таким space_id/key не зарегистрировано
                (опционально — см. примечание ниже).

        """
        ...

    @abstractmethod
    def set_space_id(self, space_id: int) -> None:
        """Установить текущий идентификатор пространства (Space ID).

        Args:
            space_id: Новый идентификатор пространства.

        """
        ...

    @abstractmethod
    def get_space_id(self) -> int:
        """Вернуть текущий идентификатор пространства (Space ID).

        Returns:
            int: Идентификатор пространства или ``NoValue.NO_SPACE_ID``,
                если Space ID ещё не установлен.

        """
        ...
