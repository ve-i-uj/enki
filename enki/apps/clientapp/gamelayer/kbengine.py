"""Реализация официального API KBEngine."""

from __future__ import annotations

from typing import TYPE_CHECKING, override

from enki.apps.clientapp.iclientapp.ikbeapi import (
    IKBEClientEntity,
    IKBEClientEntityComponent,
    IKBEClientKBEngineModule,
)
from enki.novalue import NoValue

from .gameentity import ClientGameEntity, ClientGameEntityComponent

if TYPE_CHECKING:
    from enki.apps.clientapp.iclientapp.igamestate import IGameState
    from enki.apps.clientapp.iclientapp.ilayer import IGameLayer, INetLayer


__all__ = [
    "KBEngine",
]


class _KBEngine(IKBEClientKBEngineModule):
    """Реализация официального API KBEngine для клиентского приложения.

    Предоставляет доступ к глобальному состоянию клиента (набор сущностей,
    управляемая сущность, текущее пространство) и операциям логина.
    """

    Entity: type[IKBEClientEntity] = ClientGameEntity
    """Тип сущности, используемый модулем."""

    EntityComponent: type[IKBEClientEntityComponent[ClientGameEntity]] = (
        ClientGameEntityComponent
    )
    """Тип компонента сущности, используемый модулем."""

    def __init__(self) -> None:
        super().__init__()
        self._game_layer: IGameLayer | None = None
        self._net_layer: INetLayer | None = None

    def set_net_layer(self, net_layer: INetLayer) -> None:
        """Установить сетевой слой, связанный с модулем.

        Parameters
        ----------
        net_layer : INetLayer
            Сетевой слой.

        """
        self._net_layer = net_layer

    def _get_net_layer(self) -> INetLayer:
        """Вернуть сетевой слой.

        Returns
        -------
        INetLayer
            Сетевой слой.

        Raises
        ------
        AssertionError
            Если сетевой слой не установлен.

        """
        assert self._net_layer
        return self._net_layer

    def set_game_layer(self, game_layer: IGameLayer) -> None:
        """Установить игровой слой, связанный с модулем.

        Parameters
        ----------
        game_layer : IGameLayer
            Игровой слой.

        """
        self._game_layer = game_layer

    def _get_game_layer(self) -> IGameLayer:
        """Вернуть игровой слой.

        Returns
        -------
        IGameLayer
            Игровой слой.

        Raises
        ------
        AssertionError
            Если игровой слой не установлен.

        """
        assert self._game_layer
        return self._game_layer

    @property
    def _game_state(self) -> IGameState:
        """Текущее состояние игрового слоя."""
        return self._get_game_layer().get_game_state()

    @property
    @override
    def component(self) -> str:
        """Имя компонента.

        Returns
        -------
        str
            Имя компонента (``"client"``).

        """
        return "client"

    @property
    @override
    def entities(self) -> dict[int, IKBEClientEntity]:
        """Получить все сущности, известные клиенту.

        Returns
        -------
        dict[int, IKBEClientEntity]
            Словарь ``id сущности -> экземпляр сущности``.

        """
        return self._game_state.get_entities()

    @property
    @override
    def entity_uuid(self) -> int:
        """UUID сущности, привязанный к текущему логину.

        Используется сервером при «тяжёлом» логине для проверки валидности.

        Returns
        -------
        int
            ``NoValue.NO_ID`` — если UUID не задан.

        """
        return self._game_state.get_session_key()

    @property
    @override
    def entity_id(self) -> int:
        """Id сущности, управляемой текущим клиентом.

        Returns
        -------
        int
            Id управляемой сущности или ``NoValue.NO_ENTITY_ID``, если
            такая сущность отсутствует.

        """
        return self._game_state.get_player_id()

    @property
    @override
    def spaceID(self) -> int:
        """Id пространства, в котором находится управляемая сущность.

        Returns
        -------
        int
            Id пространства или ``NoValue.NO_ID``, если управляемая
            сущность отсутствует.

        """
        player = self.player()
        if player is None:
            return NoValue.NO_ID

        return player.spaceID

    @override
    def login(self, username: str, password: str) -> None:
        """Залогиниться на сервере KBEngine.

        Примечание: если плагин и UI-слой используют событийный режим
        взаимодействия, не вызывайте метод напрямую из UI-слоя —
        сгенерируйте событие ``"login"`` с данными ``username`` и ``password``.

        Parameters
        ----------
        username : str
            Имя пользователя.
        password : str
            Пароль.

        Returns
        -------
        None

        """
        self._get_net_layer().call_login(username, password)

    @override
    def createAccount(self, username: str, password: str) -> None:
        """Запросить создание учётной записи на сервере KBEngine.

        Примечание: если плагин и UI-слой используют событийный режим
        взаимодействия, не вызывайте метод напрямую из UI-слоя —
        сгенерируйте событие ``"createAccount"`` с данными ``username``
        и ``password``.

        Parameters
        ----------
        username : str
            Желаемое имя пользователя.
        password : str
            Желаемый пароль.

        Returns
        -------
        None

        """
        self._get_net_layer().call_create_account(username, password)

    @override
    def reloginBaseapp(self) -> None:
        """Запросить повторный логин на сервере KBEngine.

        Обычно используется после разрыва соединения, чтобы быстрее
        подключиться к серверу и продолжить управлять серверной ролью.

        Примечание: если плагин и UI-слой используют событийный режим
        взаимодействия, не вызывайте метод напрямую из UI-слоя —
        сгенерируйте событие ``"reloginBaseapp"`` (без дополнительных
        данных).

        Returns
        -------
        None

        """
        self._get_net_layer().call_relogin(
            self._game_state.get_account_name(), self._game_state.get_password()
        )

    @override
    def player(self) -> IKBEClientEntity | None:
        """Получить сущность, управляемую текущим клиентом.

        Returns
        -------
        IKBEClientEntity | None
            Управляемая сущность или ``None``, если она отсутствует
            (например, не выполнен вход или соединение с сервером потеряно).

        """
        if self.entity_id == NoValue.NO_ENTITY_ID:
            return None

        return self._game_state.get_entities().get(self.entity_id)

    @override
    def resetPassword(self, username: str) -> None:
        """Запросить у loginapp сброс пароля учётной записи.

        Сервер отправит письмо для сброса пароля (обычно — функция
        «забыли пароль») на адрес электронной почты, привязанный к учётной
        записи.

        Parameters
        ----------
        username : str
            Имя пользователя.

        """
        self._get_net_layer().call_reset_password(username)

    @override
    def bindAccountEmail(self, emailaddress: str) -> None:
        """Запросить у Baseapp привязку email-адреса к учётной записи.

        Parameters
        ----------
        emailaddress : str
            Адрес электронной почты для привязки.

        Raises
        ------
        AssertionError
            Если клиент ещё не выполнил вход (``player() is None``).

        """
        self._get_net_layer().call_bind_account_email(
            self.entity_id, self._game_state.get_password(), emailaddress
        )

    @override
    def newPassword(self, oldpassword: str, newpassword: str) -> None:
        """Запросить установку нового пароля для учётной записи.

        Parameters
        ----------
        oldpassword : str
            Текущий пароль.
        newpassword : str
            Новый пароль.

        Raises
        ------
        AssertionError
            Если клиент ещё не выполнил вход (``player() is None``).

        """
        self._get_net_layer().call_set_new_password(
            self.entity_id, oldpassword, newpassword
        )

    @override
    def findEntity(self, entityID: int) -> IKBEClientEntity | None:
        """Найти сущность по её id.

        Parameters
        ----------
        entityID : int
            Id искомой сущности.

        Returns
        -------
        IKBEClientEntity | None
            Найденная сущность или ``None``, если сущность не найдена.

        """
        return self.entities.get(entityID)

    @override
    def getSpaceData(self, key: str) -> str | None:
        """Получить данные пространства по указанному ключу.

        Данные пространства устанавливаются пользователем на сервере
        через ``setSpaceData``.

        Parameters
        ----------
        key : str
            Ключ данных.

        Returns
        -------
        str | None
            Значение по ключу или ``None``, если ключ отсутствует
            (в том числе если управляемая сущность не находится
            в пространстве).

        """
        if self.spaceID == NoValue.NO_ID:
            return None

        return self._game_state.get_space_data(self.spaceID, key)


KBEngine = _KBEngine()
"""Единственный экземпляр модуля KBEngine (синглтон).

Используется как официальный API KBEngine в клиентском приложении.
"""
