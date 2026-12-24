"""Классы игровой сущности, используемой в игровом слое."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any, ClassVar, Generic, TypeVar, override

from enki.apps.clientapp.iclientapp import (
    IKBEClientEntity,
    IKBEClientEntityComponent,
)
from enki.misc import devonly
from enki.novalue import NoValue
from enki.vectors import Direction, Position

if TYPE_CHECKING:
    from collections.abc import Callable

    from enki.apps.clientapp.iclientapp import INetLayer, KBEComponentEnum


logger = logging.getLogger(__name__)

__all__ = [
    "ClientEntityBaseRemoteCall",
    "ClientEntityCellRemoteCall",
    "ClientEntityComponentBaseRemoteCall",
    "ClientEntityComponentCellRemoteCall",
    "ClientGameEntity",
    "ClientGameEntityComponent",
    "IUpdatableEntity",
    "IUpdatableEntityComponent",
]


_E = TypeVar("_E", bound=IKBEClientEntity)


class IUpdatableEntity(ABC):
    """Интерфейс для обновляемой сущности.

    Обновляемой как с сервера на клиенте, так и в обратную сторону.
    """

    @property
    @abstractmethod
    def id(self) -> int:
        """Id сущности."""

    @abstractmethod
    def __on_update_properties__(
        self,
        properties: dict[str, Any],  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Обновить свойства сущности.

        :param properties: словарь ``имя свойства -> новое значение``.
        """

    @abstractmethod
    def __on_update_component_properties__(
        self,
        component_name: str,
        properties: dict[str, Any],  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Обновить свойства компонента сущности.

        :param component_name: имя компонента.
        :param properties: словарь ``имя свойства -> новое значение``.
        """

    @abstractmethod
    def __on_remote_call__(
        self,
        method_name: str,
        args: tuple[Any, ...],  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Обработать удалённый вызов метода сущности с сервера.

        :param method_name: имя вызванного метода.
        :param args: позиционные аргументы метода.
        """

    @abstractmethod
    def __on_component_remote_call__(
        self,
        component_name: str,
        method_name: str,
        args: tuple[Any, ...],  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Обработать удалённый вызов метода компонента сущности с сервера.

        :param component_name: имя компонента.
        :param method_name: имя вызванного метода.
        :param args: позиционные аргументы метода.
        """

    @abstractmethod
    def __call_remote_method__(
        self,
        kbe_component: KBEComponentEnum,
        method_name: str,
        args: tuple[Any, ...],  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Вызвать удалённый метод сущности на сервере.

        :param kbe_component: серверный компонент (Base или Cell),
            на котором расположен вызываемый метод.
        :param method_name: имя вызываемого метода.
        :param args: позиционные аргументы метода.
        """

    @abstractmethod
    def __call_component_remote_method__(
        self,
        kbe_component: KBEComponentEnum,
        owner_attr_id: int,
        method_name: str,
        args: tuple[Any, ...],  # pyright: ignore[reportExplicitAny],
    ) -> None:
        """Вызвать удалённый метод компонента сущности на сервере.

        :param kbe_component: серверный компонент (Base или Cell),
            на котором расположен вызываемый метод.
        :param owner_attr_id: идентификатор компонента среди компонентов
            сущности-владельца.
        :param method_name: имя вызываемого метода.
        :param args: позиционные аргументы метода.
        """

    @abstractmethod
    def __on_destroy__(self) -> None:
        """Обработать уничтожение сущности.

        Вызывается при уничтожении сущности для выполнения необходимых
        действий по очистке и установке признака уничтожения.
        """

    @abstractmethod
    def __on_update_space_id__(
        self,
        space_id: int,
    ) -> None:
        """Обновить идентификатор пространства, в котором находится сущность.

        :param space_id: новый идентификатор пространства.
        """


class _ClientEntityRemoteCall:
    """Удалённый вызов метода сущности."""

    def __init__(self, entity: IUpdatableEntity) -> None:
        """Инициализирует объект.

        :param entity: сущность, от имени которой выполняются удалённые вызовы.
        """
        self._entity: IUpdatableEntity = entity

    def call_remote_method(
        self,
        kbe_component: KBEComponentEnum,
        method_name: str,
        args: tuple[Any, ...],  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Вызвать удалённый метод сущности на серверном компоненте.

        :param kbe_component: серверный компонент (Base или Cell),
            на котором расположен вызываемый метод.
        :param method_name: имя вызываемого метода.
        :param args: позиционные аргументы метода.
        """
        self._entity.__call_remote_method__(kbe_component, method_name, args)

    @override
    def __str__(self) -> str:
        return f"{self.__class__.__name__}()"


class ClientEntityBaseRemoteCall(_ClientEntityRemoteCall):
    """Удалённый вызов метода сущности на серверном компоненте ``Base``."""


class ClientEntityCellRemoteCall(_ClientEntityRemoteCall):
    """Удалённый вызов метода сущности на серверном компоненте ``Cell``."""


_C = TypeVar("_C", bound=ClientEntityCellRemoteCall)
_B = TypeVar("_B", bound=ClientEntityBaseRemoteCall)


class _IClientGameEntity(IKBEClientEntity, IUpdatableEntity, ABC, Generic[_C, _B]):
    """Интерфейс клиентской игровой сущности.

    Объединяет интерфейс KBE-клиентской сущности и интерфейс обновляемой
    сущности, а также типизированный доступ к удалённым вызовам на серверных
    компонентах ``Cell`` и ``Base``.
    """

    @property
    @abstractmethod
    def cell(self) -> _C:
        """Объект для удалённых вызовов на серверном компоненте ``Cell``."""

    @property
    @abstractmethod
    def base(self) -> _B:
        """Объект для удалённых вызовов на серверном компоненте ``Base``."""


# ------------ Компонент сущности ---------------


class IUpdatableEntityComponent(ABC):
    """Интерфейс обновляемого компонента сущности."""

    @abstractmethod
    def get_updatable_entity(self) -> IUpdatableEntity:
        """Получить обновляемую сущность."""

    @abstractmethod
    def get_owner_attr_id(self) -> int:
        """Получить id атрибута сущности, к которому привязан компонент."""


class _ClientEntityComponentRemoteCall:
    """Удалённый вызов метода компонента сущности."""

    def __init__(self, e_component: IUpdatableEntityComponent) -> None:
        """Инициализирует объект.

        :param e_component: компонент игровой сущности, от имени которого
            выполняются удалённые вызовы.
        """
        self._e_component: IUpdatableEntityComponent = e_component

    def call_remote_method(
        self,
        kbe_component: KBEComponentEnum,
        method_name: str,
        args: tuple[Any, ...],  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Вызвать удалённый метод компонента сущности на серверном компоненте.

        Делегирует вызов ``owner``-сущности компонента, передавая ему
        ``owner_attr_id`` компонента для однозначной его идентификации.

        :param kbe_component: серверный компонент (Base или Cell),
            на котором расположен вызываемый метод.
        :param method_name: имя вызываемого метода.
        :param args: позиционные аргументы метода.
        """
        entity = self._e_component.get_updatable_entity()
        owner_attr_id = self._e_component.get_owner_attr_id()
        entity.__call_component_remote_method__(
            kbe_component, owner_attr_id, method_name, args
        )


class ClientEntityComponentBaseRemoteCall(_ClientEntityComponentRemoteCall):
    """Удалённый вызов метода компонента сущности на серверном компоненте ``Base``."""


class ClientEntityComponentCellRemoteCall(_ClientEntityComponentRemoteCall):
    """Удалённый вызов метода компонента сущности на серверном компоненте ``Cell``."""


_C_CO = TypeVar("_C_CO", bound=ClientEntityComponentCellRemoteCall)
_B_CO = TypeVar("_B_CO", bound=ClientEntityComponentBaseRemoteCall)


class _IKBEClientEntityComponent(
    IKBEClientEntityComponent[_E],
    ABC,
    Generic[_E, _C_CO, _B_CO],
):
    """Интерфейс компонента сущности с удалёнными вызовами на сервер."""

    @property
    @abstractmethod
    def cell(self) -> _C_CO:
        """Объект для удалённых вызовов на серверном компоненте ``Cell``."""

    @property
    @abstractmethod
    def base(self) -> _B_CO:
        """Объект для удалённых вызовов на серверном компоненте ``Base``."""


class ClientGameEntity(
    _IClientGameEntity[
        ClientEntityCellRemoteCall,
        ClientEntityBaseRemoteCall,
    ],
    ABC,
):
    """Родительский класс для всех игровых сущностей в игровом слое.

    Хранит свойства сущности, набор её компонентов и предоставляет методы
    для обновления свойств и удалённых вызовов на сервер.
    """

    def __init__(
        self,
        entity_id: int,
        is_player: bool,  # noqa: FBT001
        layer: INetLayer,
    ) -> None:
        """Инициализирует объект.

        :param entity_id: идентификатор сущности.
        :param is_player: признак того, что сущность является игроком.
        :param layer: сетевой слой, через который выполняются удалённые вызовы.
        """
        self._id: int = entity_id
        self._net_layer: INetLayer = layer

        self._components: dict[str, ClientGameEntityComponent] = {}
        self._component_by_owner_attr_id: dict[int, ClientGameEntityComponent] = {
            comp.owner_attr_id: comp for comp in self._components.values()
        }

        self._isDestroyed: bool = False
        self._onGround: bool = False

        self._position: Position = Position()
        self._direction: Direction = Direction()
        self._spaceID: int = NoValue.NO_ID

        self._inWorld: bool = False
        self._isPlayer: bool = is_player

    @property
    @override
    def id(self) -> int:
        """Id сущности."""
        return self._id

    @property
    @override
    def cell(self) -> ClientEntityCellRemoteCall:
        """Объект для удалённых вызовов на серверном компоненте ``Cell``.

        Должен переопределяться в сгенерированных сущностях.

        :raises NotImplementedError: если не переопределён.
        """
        raise NotImplementedError

    @property
    @override
    def base(self) -> ClientEntityBaseRemoteCall:
        """Объект для удалённых вызовов на серверном компоненте ``Base``.

        Должен переопределяться в сгенерированных сущностях.

        :raises NotImplementedError: если не переопределён.
        """
        raise NotImplementedError

    def get_component_by_owner_attr_id(
        self, owner_attr_id: int
    ) -> ClientGameEntityComponent:
        """Получить компонент сущности по его идентификатору.

        :param owner_attr_id: идентификатор компонента среди компонентов
            сущности.
        :return: компонент сущности.
        :raises KeyError: если компонент с таким ``owner_attr_id`` отсутствует.
        """
        return self._component_by_owner_attr_id[owner_attr_id]

    @override
    def __on_update_properties__(
        self,
        properties: dict[
            str,
            Any,  # pyright: ignore[reportExplicitAny]
        ],
    ) -> None:
        """Обновить свойства сущности.

        Если сущность уничтожена — обновление игнорируется (с предупреждением
        в лог). Свойства ``position`` и ``direction`` мержатся с текущими
        значениями через ``merge``.

        :param properties: словарь ``имя свойства -> новое значение``.
        """
        logger.debug("%s: %s", self, devonly.func_args_values())
        if self._isDestroyed:
            logger.warning(
                "The entity properties cannot be updated "
                "because the entity has been destroyed (properties=%s)",
                properties,
            )
            return

        for name, value in properties.items():  # pyright: ignore[reportAny]
            if name in self._components:
                continue

            if name.startswith("_"):
                name = name.lstrip("_")

            old_value = getattr(self, f"_{name}")  # pyright: ignore[reportAny]
            setattr(self, f"_{name}", value)

            set_method = getattr(self, f"set_{name}", None)
            if set_method is not None:
                set_method(old_value)

    @override
    def __on_update_component_properties__(
        self,
        component_name: str,
        properties: dict[str, Any],  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Обновить свойства компонента сущности.

        Если сущность уничтожена — обновление игнорируется (с предупреждением
        в лог).

        :param component_name: имя компонента.
        :param properties: словарь ``имя свойства -> новое значение``.
        """
        logger.debug("%s: %s", self, devonly.func_args_values())
        if self._isDestroyed:
            logger.warning(
                "The entity properties cannot be updated "
                "because the entity has been destroyed (properties=%s)",
                properties,
            )
            return

        comp: ClientGameEntityComponent = getattr(  # pyright: ignore[reportAny]
            self,
            component_name,
        )
        for name, value in properties.items():  # pyright: ignore[reportAny]
            old_value = getattr(comp, f"_{name}")  # pyright: ignore[reportAny]
            setattr(comp, f"_{name}", value)

            # TODO(burov_alexey@mail.ru): проверить, что set-метод должен
            # искаться у компонента, а не у сущности.
            set_method = getattr(self, f"set_{name}", None)
            if set_method is not None:
                set_method(old_value)

    @override
    def __on_remote_call__(
        self,
        method_name: str,
        args: tuple[Any, ...],  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Обработать удалённый вызов метода сущности с сервера.

        Если сущность уничтожена — вызов игнорируется (с предупреждением
        в лог).

        :param method_name: имя вызванного метода.
        :param args: позиционные аргументы метода.
        """
        logger.debug("%s: %s", self, devonly.func_args_values())
        if self._isDestroyed:
            logger.warning(
                "The entity cannot handle the remote "
                "call because the entity has been destroyed"
            )
            return
        method = getattr(self, method_name)  # pyright: ignore[reportAny]
        method(*args)

    @override
    def __on_component_remote_call__(
        self,
        component_name: str,
        method_name: str,
        args: tuple[Any, ...],  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Обработать удалённый вызов метода компонента сущности с сервера.

        Если сущность уничтожена — вызов игнорируется (с предупреждением
        в лог).

        :param component_name: имя компонента.
        :param method_name: имя вызванного метода.
        :param args: позиционные аргументы метода.
        """
        logger.debug("%s: %s", self, devonly.func_args_values())
        if self._isDestroyed:
            logger.warning(
                "The entity cannot handle the remote "
                "call because the entity has been destroyed"
            )
            return
        comp: ClientGameEntityComponent = getattr(  # pyright: ignore[reportAny]
            self,
            component_name,
        )
        method: Callable[..., None] = getattr(  # pyright: ignore[reportAny]
            comp,
            method_name,
        )
        method(*args)

    @override
    def __call_remote_method__(
        self,
        kbe_component: KBEComponentEnum,
        method_name: str,
        args: tuple[Any, ...],  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Вызвать удалённый метод сущности на сервере.

        :param kbe_component: серверный компонент (Base или Cell),
            на котором расположен вызываемый метод.
        :param method_name: имя вызываемого метода.
        :param args: позиционные аргументы метода.
        """
        logger.debug("%s: %s", self, devonly.func_args_values())
        self._net_layer.call_entity_remote_method(
            self.className, self._id, kbe_component, method_name, args
        )

    @override
    def __call_component_remote_method__(
        self,
        kbe_component: KBEComponentEnum,
        owner_attr_id: int,
        method_name: str,
        args: tuple[Any, ...],  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Вызвать удалённый метод компонента сущности на сервере.

        :param kbe_component: серверный компонент (Base или Cell),
            на котором расположен вызываемый метод.
        :param owner_attr_id: идентификатор компонента среди компонентов
            сущности-владельца.
        :param method_name: имя вызываемого метода.
        :param args: позиционные аргументы метода.
        """
        logger.debug("%s: %s", self, devonly.func_args_values())
        comp = self._component_by_owner_attr_id[owner_attr_id]
        self._net_layer.call_component_remote_method(
            self.className,
            self._id,
            kbe_component,
            comp.name,
            method_name,
            args,
        )

    @override
    def __on_destroy__(self) -> None:
        """Обработать уничтожение сущности.

        Устанавливает признак уничтожения сущности в ``True``.
        """
        self._isDestroyed = True

    @override
    def __on_update_space_id__(
        self,
        space_id: int,
    ) -> None:
        """Обновить идентификатор пространства, в котором находится сущность.

        :param space_id: новый идентификатор пространства.
        """
        self._spaceID = space_id

    @override
    def __str__(self) -> str:
        return f"{self.__class__.__name__}(id={self._id})"

    @property
    @override
    def position(self) -> Position:
        """Позиция сущности в мировом пространстве."""
        return self._position

    @property
    @override
    def direction(self) -> Direction:
        """Направление сущности в мировом пространстве."""
        return self._direction

    @property
    @override
    def spaceID(self) -> int:
        """Id пространства, в котором находится сущность.

        ``NoValue.NO_ID``, если сущность не находится в пространстве.
        """
        return self._spaceID

    @property
    @override
    def isDestroyed(self) -> bool:
        """Признак того, что сущность уничтожена."""
        return self._isDestroyed

    @property
    @override
    def isOnGround(self) -> bool:
        """Признак того, что сущность стоит на земле."""
        return self._onGround

    @property
    @override
    def inWorld(self) -> bool:
        """Признак того, что сущность находится в мире."""
        return self._inWorld

    @override
    def baseCall(
        self,
        methodName: str,
        methodArgs: list[Any],  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Вызвать метод сущности, расположенный на серверном компоненте ``Base``.

        Если у объекта ``base`` нет метода с именем ``methodName`` —
        выводится предупреждение в лог, вызов игнорируется.

        :param methodName: имя вызываемого метода.
        :param methodArgs: позиционные аргументы метода.
        """
        method: Callable[..., None] | None = getattr(self.base, methodName, None)
        if method is None:
            logger.warning('The "base" attribute has no method "%s"', methodName)
            return

        method(*methodArgs)

    @override
    def cellCall(
        self,
        methodName: str,
        methodArgs: list[Any],  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Вызвать метод сущности, расположенный на серверном компоненте ``Cell``.

        Если у объекта ``cell`` нет метода с именем ``methodName`` —
        выводится предупреждение в лог, вызов игнорируется.

        :param methodName: имя вызываемого метода.
        :param methodArgs: позиционные аргументы метода.
        """
        method: Callable[..., None] | None = getattr(self.cell, methodName, None)
        if method is None:
            logger.warning('The "cell" attribute has no method "%s"', methodName)
            return

        method(*methodArgs)

    @override
    def isPlayer(self) -> bool:
        """Признак того, что сущность является игроком.

        :return: ``True``, если сущность управляется текущим клиентом.
        """
        return self._isPlayer

    @override
    def getComponent(
        self,
        componentName: str,
        all: bool,
    ) -> list[ClientGameEntityComponent]:
        """Получить компоненты сущности.

        Примечание: имя параметра ``all`` сохранено для совместимости
        с официальным KBEngine API, несмотря на затенение builtin.

        :param componentName: имя запрашиваемого компонента
            (используется, если ``all`` равно ``False``).
        :param all: если ``True`` — вернуть все компоненты сущности,
            иначе — только компонент с именем ``componentName``.
        :return: список компонентов; пустой список, если компонент
            не найден.
        """
        if all:
            return list(self._components.values())
        comp = self._components.get(componentName)
        if comp is None:
            logger.warning('There is no component "%s"', componentName)
            return []

        return [comp]

    @override
    def fireEvent(
        self,
        eventName: str,
        *args: Any,  # pyright: ignore[reportAny, reportExplicitAny]
    ) -> None:
        """Сгенерировать событие сущности.

        На текущий момент не реализовано.

        :param eventName: имя события.
        :param args: аргументы события.
        """
        logger.warning('The "fireEvent" method is not implemented')

    @override
    def registerEvent(
        self,
        eventName: str,
        callback: Callable,  # pyright: ignore[reportUnknownParameterType, reportMissingTypeArgument]
    ) -> None:
        """Зарегистрировать обработчик события сущности.

        На текущий момент не реализовано.

        :param eventName: имя события.
        :param callback: функция-обработчик события.
        """
        logger.warning('The "registerEvent" method is not implemented')

    @override
    def deregisterEvent(
        self,
        eventName: str,
        callback: Callable,  # pyright: ignore[reportUnknownParameterType, reportMissingTypeArgument]
    ) -> None:
        """Снять регистрацию обработчика события сущности.

        На текущий момент не реализовано.

        :param eventName: имя события.
        :param callback: функция-обработчик события.
        """
        logger.warning('The "deregisterEvent" method is not implemented')

    @override
    def onDestroy(self) -> None:
        """Вызывается при уничтожении сущности."""
        logger.info("%s: %s", self, devonly.func_args_values())
        self._isDestroyed = True

    @override
    def onEnterWorld(self) -> None:
        """Вызывается, когда сущность появляется в мире.

        Устанавливает признак ``inWorld`` в ``True``.
        """
        logger.info("%s: %s", self, devonly.func_args_values())
        self._inWorld = True

    @override
    def onLeaveWorld(self) -> None:
        """Вызывается, когда сущность покидает мир.

        Устанавливает признак ``inWorld`` в ``False``.
        """
        logger.info("%s: %s", self, devonly.func_args_values())
        self._inWorld = False

    @override
    def onEnterSpace(self) -> None:
        """Вызывается, когда сущность появляется в пространстве.

        На текущий момент — заглушка (только логирование).
        """
        logger.info("%s: %s", self, devonly.func_args_values())

    @override
    def onLeaveSpace(self) -> None:
        """Вызывается, когда сущность покидает пространство.

        На текущий момент — заглушка (только логирование).
        """
        logger.info("%s: %s", self, devonly.func_args_values())


class ClientGameEntityComponent(
    IUpdatableEntityComponent,
    _IKBEClientEntityComponent[
        ClientGameEntity,
        ClientEntityComponentCellRemoteCall,
        ClientEntityComponentBaseRemoteCall,
    ],
):
    """Компонент игровой сущности (т.е. сущность в свойстве).

    Родительский класс для всех сгенерированных компонентов игровых сущностей.
    """

    CLS_ID: ClassVar[int] = NoValue.NO_ENTITY_CLS_ID
    """Идентификатор класса компонента на сервере (по умолчанию отсутствует)."""

    def __init__(self, entity: ClientGameEntity, owner_attr_id: int) -> None:
        """Инициализирует объект.

        :param entity: сущность-владелец компонента.
        :param owner_attr_id: идентификатор компонента среди компонентов
            сущности-владельца.
        """
        self._entity: ClientGameEntity = entity
        self._owner_attr_id: int = owner_attr_id

    @override
    def get_updatable_entity(self) -> ClientGameEntity:
        """Получить обновляемую сущность."""
        return self._entity

    @override
    def get_owner_attr_id(self) -> int:
        """Получить id атрибута сущности, к которому привязан компонент."""
        return self._owner_attr_id

    @property
    def owner_attr_id(self) -> int:
        """Идентификатор компонента среди компонентов сущности-владельца."""
        return self._owner_attr_id

    @property
    @override
    def cell(self) -> ClientEntityComponentCellRemoteCall:
        """Объект для удалённых вызовов на серверном компоненте ``Cell``.

        Должен переопределяться в сгенерированных компонентах.

        :raises NotImplementedError: если не переопределён.
        """
        raise NotImplementedError

    @property
    @override
    def base(self) -> ClientEntityComponentBaseRemoteCall:
        """Объект для удалённых вызовов на серверном компоненте ``Base``.

        Должен переопределяться в сгенерированных компонентах.

        :raises NotImplementedError: если не переопределён.
        """
        raise NotImplementedError

    @property
    @override
    def ownerID(self) -> int:
        """Id сущности-владельца компонента.

        :return: идентификатор сущности-владельца.
        """
        return self._entity.id

    @property
    @override
    def owner(self) -> ClientGameEntity:
        """Сущность-владелец компонента.

        :return: сущность, к которой прикреплён компонент.
        """
        return self._entity

    @property
    @override
    def name(self) -> str:
        """Имя компонента.

        По умолчанию отсутствует (``NoValue.NO_COMPONENT_NAME``),
        переопределяется в сгенерированных компонентах.
        """
        return NoValue.NO_COMPONENT_NAME

    @property
    def className(self) -> str:  # noqa: N802
        """Имя класса компонента."""
        return self.__class__.__name__

    @property
    @override
    def isDestroyed(self) -> bool:
        """Признак того, что сущность-владелец (а значит, и компонент) уничтожена."""
        return self._entity.isDestroyed

    @override
    def onAttached(self, owner: ClientGameEntity) -> None:
        """Вызывается при прикреплении компонента к сущности.

        :param owner: сущность, к которой прикреплён компонент.
        """

    @override
    def onDetached(self, owner: ClientGameEntity) -> None:
        """Вызывается при отсоединении компонента от сущности.

        :param owner: сущность, от которой отсоединён компонент.
        """

    @override
    def onEnterWorld(self) -> None:
        """Вызывается, когда сущность-владелец появляется в мире."""

    @override
    def onLeaveWorld(self) -> None:
        """Вызывается, когда сущность-владелец покидает мир."""

    @override
    def onEnterSpace(self) -> None:
        """Вызывается, когда сущность-владелец появляется в пространстве."""

    @override
    def onLeaveSpace(self) -> None:
        """Вызывается, когда сущность-владелец покидает пространство."""

    @override
    def __str__(self) -> str:
        return f"{self.__class__.__name__}(owner={self._entity})"
