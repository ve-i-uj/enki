"""Реализация официального API KBEngine."""

from __future__ import annotations

from typing import TYPE_CHECKING, NoReturn, cast, override

from enki.novalue import NoValue

from .gameentity import ClientGameEntity, ClientGameEntityComponent
from .kbeapi import IKBEClientKBEngineModule
from .layer import ilayer

if TYPE_CHECKING:
    from .layer.thlayer import GameState, ThreadedGameLayer, ThreadedNetLayer


class _KBEngine(IKBEClientKBEngineModule[ClientGameEntity, ClientGameEntityComponent]):
    """Реализация официального API KBEngine для клиентского приложения.

    Предоставляет доступ к глобальному состоянию клиента (набор сущностей,
    управляемая сущность, текущее пространство) и операциям логина.
    """

    Entity: type[ClientGameEntity] = ClientGameEntity
    """Тип сущности, используемый модулем."""

    EntityComponent: type[ClientGameEntityComponent] = ClientGameEntityComponent
    """Тип компонента сущности, используемый модулем."""

    @property
    def _game(self) -> ThreadedGameLayer:
        """Игровой слой (threaded-реализация)."""
        return cast("ThreadedGameLayer", ilayer.get_game_layer())

    @property
    def _game_state(self) -> GameState:
        """Текущее состояние игрового слоя."""
        return self._game.get_game_state()

    @property
    def _net(self) -> ThreadedNetLayer:
        """Сетевой слой (threaded-реализация)."""
        return cast("ThreadedNetLayer", ilayer.get_net_layer())

    @property
    @override
    def component(self) -> str:
        """Имя компонента.

        Returns
        -------
        str
            Имя компонента (обычно ``"client"``).

        """
        return "client"

    @property
    @override
    def entities(self) -> dict[int, ClientGameEntity]:
        """Получить все сущности, известные клиенту.

        Returns
        -------
        dict[int, ClientGameEntity]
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
        # TODO(burov_alexey@mail.ru): [2022-11-21 10:46]
        # Это App._relogin_data.rnd_uuid в игре это ни к чему. Повторный логин
        # сделает приложение само. Но можно передавать при создании сущности.
        return NoValue.NO_ID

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
        self._net.call_login(username, password)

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
        self._net.call_create_account(username, password)

    @override
    def reloginBaseapp(self) -> NoReturn:
        """Запросить повторный логин на сервере KBEngine.

        Обычно используется после разрыва соединения, чтобы быстрее
        подключиться к серверу и продолжить управлять серверной ролью.

        Примечание: если плагин и UI-слой используют событийный режим
        взаимодействия, не вызывайте метод напрямую из UI-слоя —
        сгенерируйте событие ``"reloginBaseapp"`` (без дополнительных
        данных).

        Raises
        ------
        NotImplementedError
            Метод пока не реализован: повторным логином должно заниматься
            приложение, а не игровой слой.

        """
        # TODO(burov_alexey@mail.ru): [2022-11-21 11:30]
        # Пока, думаю, он не нужен, т.к. перелогином должно заниматься
        # приложение, а не игровой слой.
        raise NotImplementedError

    @override
    def player(self) -> ClientGameEntity | None:
        """Получить сущность, управляемую текущим клиентом.

        Returns
        -------
        ClientGameEntity | None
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
        self._net.call_reset_password(username)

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
        assert self.player() is not None, "You need to login at first"
        self._net.call_bind_account_email(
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
        assert self.player() is not None, "You need to login at first"
        self._net.call_set_new_password(self.entity_id, oldpassword, newpassword)

    @override
    def findEntity(self, entityID: int) -> ClientGameEntity | None:
        """Найти сущность по её id.

        Parameters
        ----------
        entityID : int
            Id искомой сущности.

        Returns
        -------
        ClientGameEntity | None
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
        return self._game_state.space_data.get(self.spaceID, {}).get(key)


KBEngine = _KBEngine()
"""Единственный экземпляр модуля KBEngine (синглтон).

Используется как официальный API KBEngine в клиентском приложении.
"""
