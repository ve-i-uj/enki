"""API of the KBEngine client plugin.

Based on the official KBEngine documentation:
https://github.com/kbengine/kbengine/blob/master/docs/api/kbengine_api(en).chm

"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any, Generic, TypeVar

if TYPE_CHECKING:
    from collections.abc import Callable

    from enki.vectors import Direction, Position


__all__ = [
    "IKBEClientEntity",
    "IKBEClientEntityComponent",
    "IKBEClientKBEngineModule",
]


_E = TypeVar("_E", bound="IKBEClientEntity")
"""Тип сущности KBEngine (клиентской)."""


class IKBEClientEntity(ABC):
    """Interface for a KBEngine entity.

    Based on the official KBEngine documentation:
    https://github.com/kbengine/kbengine/blob/master/docs/api/kbengine_api(en).chm

    """

    @property
    @abstractmethod
    def direction(self) -> Direction:
        """Orientation of the entity in world space.

        Data is synchronized from the server to the client.

        Type:
            Vector3, containing (roll, pitch, yaw) in radians.

        """

    @property
    @abstractmethod
    def id(self) -> int:
        """Entity identifier.

        Returns
        -------
        int
            Unique identifier of the entity on the server.

        """

    @property
    @abstractmethod
    def position(self) -> Position:
        """Coordinates (x, y, z) of the entity in world space.

        Data is synchronized from the server to the client.

        Returns
        -------
        Position
            Position vector (x, y, z).

        """

    @property
    @abstractmethod
    def spaceID(self) -> int:  # noqa: N802
        """Identifier of the space where the entity is located.

        Can be understood as a scene, room, or instance.

        Returns
        -------
        int
            Space identifier, or 0 if the entity is not in any space.

        """

    @property
    @abstractmethod
    def isOnGround(self) -> bool:  # noqa: N802
        """Whether the entity is on the ground.

        For client-controlled entities, the value is synchronized to the server
        when changed. For other entities, it's synchronized from server to client.

        Returns
        -------
        bool
            True if the entity is on the ground, False otherwise.

        """

    @property
    @abstractmethod
    def inWorld(self) -> bool:  # noqa: N802
        """Whether the entity is in the world.

        Returns
        -------
        bool
            True if the entity has entered the world, False otherwise.

        """

    @property
    @abstractmethod
    def className(self) -> str:  # noqa: N802
        """Entity class name.

        Returns
        -------
        str
            Name of the entity class as defined on the server.

        """

    @property
    @abstractmethod
    def isDestroyed(self) -> bool:  # noqa: N802
        """Whether the entity is destroyed.

        Returns
        -------
        bool
            True if the entity has been destroyed, False otherwise.

        """

    @abstractmethod
    def baseCall(  # noqa: N802
        self,
        methodName: str,  # noqa: N803
        methodArgs: list[Any],  # noqa: N803  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Call a method on the base part of the entity.

        Note:
            The entity must have a base part on the server.
            Only client-controlled entities can use this method.

        Example:
            entity.baseCall("reqCreateAvatar", roleType, name)

        Parameters
        ----------
        methodName : str
            Method name
        methodArgs : list[Any]
            List of method arguments

        Returns
        -------
        None
            Remote calls cannot block waiting for return, so no return value.

        """

    @abstractmethod
    def cellCall(  # noqa: N802
        self,
        methodName: str,  # noqa: N803
        methodArgs: list[Any],  # noqa: N803  # pyright: ignore[reportExplicitAny]
    ) -> None:
        """Call a method on the cell part of the entity.

        Note:
            The entity must have a cell part on the server.
            Only client-controlled entities can use this method.

        Example:
            entity.cellCall("attack", target_id, damage)

        Parameters
        ----------
        methodName : str
            Method name
        methodArgs : list[Any]
            List of method arguments

        Returns
        -------
        None
            Remote calls cannot block waiting for return, so no return value.

        """

    @abstractmethod
    def onDestroy(self) -> None:  # noqa: N802
        """Fire when the entity is destroyed.

        After this callback the entity becomes invalid and should not be used.
        """

    @abstractmethod
    def onEnterWorld(self) -> None:  # noqa: N802
        """Fire when the entity enters the world.

        For non-client-controlled entities: indicates the entity has entered
        the view scope of the client-controlled entity on the server.

        For client-controlled entities: indicates the entity has created
        a cell on the server and entered the space.

        """

    @abstractmethod
    def onLeaveWorld(self) -> None:  # noqa: N802
        """Fire when the entity leaves the world.

        For non-client-controlled entities: indicates the entity has left
        the view scope of the client-controlled entity on the server.

        For client-controlled entities: indicates the entity has destroyed
        the cell on the server and left the space.

        """

    @abstractmethod
    def onEnterSpace(self) -> None:  # noqa: N802
        """Fire when the client-controlled entity enters a new space.

        Only relevant for the entity controlled by the current client.
        """

    @abstractmethod
    def onLeaveSpace(self) -> None:  # noqa: N802
        """Fire when the client-controlled entity leaves the current space.

        Only relevant for the entity controlled by the current client.
        """

    @abstractmethod
    def isPlayer(self) -> bool:  # noqa: N802
        """Check if the entity is the player controlled by the current client.

        Returns
        -------
        bool
            True if the entity is the player, False otherwise.

        """

    @abstractmethod
    def getComponent(  # noqa: N802
        self,
        componentName: str,  # noqa: N803
        all: bool,  # noqa: A002, FBT001
    ) -> list[Any]:  # pyright: ignore[reportExplicitAny]
        """Get component instances of the specified type attached to the entity.

        Note:
            The parameter name ``all`` is kept for compatibility with the
            official KBEngine API despite shadowing the builtin.

        Parameters
        ----------
        componentName : str
            The component type name
        all : bool
            If True, returns all instances of the same type of component,
            otherwise returns only the first instance or empty list.

        Returns
        -------
        list[Any]
            List of component instances (empty if not found).

        """

    @abstractmethod
    def fireEvent(  # noqa: N802
        self,
        eventName: str,  # noqa: N803
        *args: Any,  # noqa: ANN401  # pyright: ignore[reportAny, reportExplicitAny]
    ) -> None:
        """Trigger entity events.

        Parameters
        ----------
        eventName : str
            Name of the event to trigger
        *args : Any
            Event data to be attached (variable parameters)

        """

    @abstractmethod
    def registerEvent(  # noqa: N802
        self,
        eventName: str,  # noqa: N803
        callback: Callable,  # pyright: ignore[reportUnknownParameterType, reportMissingTypeArgument]
    ) -> None:
        """Register entity event listeners.

        Parameters
        ----------
        eventName : str
            Name of the event to listen for
        callback : Callable
            Callback method to execute when the event fires

        """

    @abstractmethod
    def deregisterEvent(  # noqa: N802
        self,
        eventName: str,  # noqa: N803
        callback: Callable,  # pyright: ignore[reportUnknownParameterType, reportMissingTypeArgument]
    ) -> None:
        """Deregister entity event listeners.

        Parameters
        ----------
        eventName : str
            Name of the event to stop listening for
        callback : Callable
            Callback method to remove from event listeners

        """


class IKBEClientEntityComponent(ABC, Generic[_E]):
    """KBEngine client entity component API.

    A component is an entity attached to an owner entity as a property.
    Components are identified within the owner by ``owner_attr_id``.
    """

    @property
    @abstractmethod
    def owner(self) -> _E:
        """Get the owner entity of this component.

        Returns
        -------
        _E
            The entity that owns this component.

        """

    @property
    @abstractmethod
    def ownerID(self) -> int:  # noqa: N802
        """Get the ID of the owner entity.

        Returns
        -------
        int
            ID of the entity that owns this component.

        """

    @property
    @abstractmethod
    def name(self) -> str:
        """Get the name of this component.

        Returns
        -------
        str
            Component name as defined on the server.

        """

    @property
    @abstractmethod
    def isDestroyed(self) -> bool:  # noqa: N802
        """Check if the component is destroyed.

        Returns
        -------
        bool
            True if destroyed, False otherwise.

        """

    @abstractmethod
    def onAttached(self, owner: _E) -> None:  # noqa: N802
        """Fire when the component is attached to an entity.

        Parameters
        ----------
        owner : _E
            The entity that this component is being attached to.

        """

    @abstractmethod
    def onDetached(self, owner: _E) -> None:  # noqa: N802
        """Fire when the component is detached from an entity.

        Parameters
        ----------
        owner : _E
            The entity that this component is being detached from.

        """

    @abstractmethod
    def onEnterWorld(self) -> None:  # noqa: N802
        """Fire when the owner entity enters the world.

        See ``IKBEClientEntity.onEnterWorld`` for details.
        """

    @abstractmethod
    def onLeaveWorld(self) -> None:  # noqa: N802
        """Fire when the owner entity leaves the world.

        See ``IKBEClientEntity.onLeaveWorld`` for details.
        """

    @abstractmethod
    def onEnterSpace(self) -> None:  # noqa: N802
        """Fire when the owner entity enters a space.

        Only relevant for the entity controlled by the current client.
        """

    @abstractmethod
    def onLeaveSpace(self) -> None:  # noqa: N802
        """Fire when the owner entity leaves a space.

        Only relevant for the entity controlled by the current client.
        """


class IKBEClientKBEngineModule(ABC):
    """The interface of the KBEngine module.

    The module provides access to the global client state: the set of entities,
    the controlled entity, the current space, and login-related operations.
    """

    Entity: type[IKBEClientEntity]
    """Type of entity used by the module (concrete implementation)."""

    EntityComponent: type[
        IKBEClientEntityComponent[Any],  # pyright: ignore[reportExplicitAny]
    ]
    """Type of entity component used by the module (concrete implementation)."""

    @property
    @abstractmethod
    def component(self) -> str:
        """Get the component name.

        Returns
        -------
        str
            Component name (usually ``"client"``).

        """

    @property
    @abstractmethod
    def entities(self) -> dict[int, IKBEClientEntity]:
        """Get all entities in the client.

        Returns
        -------
        dict[int, IKBEClientEntity]
            Dictionary mapping entity IDs to entity instances.

        """

    @property
    @abstractmethod
    def entity_uuid(self) -> int:
        """Get the UUID of the entity for login binding.

        When using the relogin functionality, the server compares this ID
        to determine validity.

        Returns
        -------
        int
            Entity UUID, or 0 if not yet assigned.

        """

    @property
    @abstractmethod
    def entity_id(self) -> int:
        """Get the ID of the entity controlled by the current client.

        Returns
        -------
        int
            Controlled entity ID, or 0 if no entity is controlled.

        """

    @property
    @abstractmethod
    def spaceID(self) -> int:  # noqa: N802
        """Get the ID of the space where the controlled entity is located.

        Returns
        -------
        int
            Space ID, or 0 if not in any space.

        """

    @abstractmethod
    def login(self, username: str, password: str) -> None:
        """Login to the KBEngine server.

        Note: If using event interaction mode with the UI layer,
        trigger a "login" event instead of calling directly.

        Parameters
        ----------
        username : str
            Account username
        password : str
            Account password

        Returns
        -------
        None

        """

    @abstractmethod
    def createAccount(self, username: str, password: str) -> None:  # noqa: N802
        """Create a new account on the KBEngine server.

        Note: If using event interaction mode with the UI layer,
        trigger a "createAccount" event instead of calling directly.

        Parameters
        ----------
        username : str
            Desired username
        password : str
            Desired password

        Returns
        -------
        None

        """

    @abstractmethod
    def reloginBaseapp(self) -> None:  # noqa: N802
        """Re-login to the KBEngine server after connection loss.

        Used to reconnect to the server quickly and continue controlling
        the server character.

        Note: If using event interaction mode with the UI layer,
        trigger a "reloginBaseapp" event instead of calling directly.

        Returns
        -------
        None

        """

    @abstractmethod
    def player(self) -> IKBEClientEntity | None:
        """Get the entity controlled by the current client.

        Returns
        -------
        IKBEClientEntity | None
            Controlled entity, or None if it doesn't exist
            (e.g., before login or after connection loss).

        """

    @abstractmethod
    def resetPassword(self, username: str) -> None:  # noqa: N802
        """Request password reset for an account.

        The server will send a password reset email to the account's
        bound email address.

        Parameters
        ----------
        username : str
            Username of the account

        Returns
        -------
        None

        """

    @abstractmethod
    def bindAccountEmail(self, emailaddress: str) -> None:  # noqa: N802
        """Bind an email address to the account.

        Parameters
        ----------
        emailaddress : str
            Email address to bind

        Returns
        -------
        None

        """

    @abstractmethod
    def newPassword(self, oldpassword: str, newpassword: str) -> None:  # noqa: N802
        """Set a new password for the account.

        Parameters
        ----------
        oldpassword : str
            Current password
        newpassword : str
            New password

        Returns
        -------
        None

        """

    @abstractmethod
    def findEntity(self, entityID: int) -> IKBEClientEntity | None:  # noqa: N802, N803
        """Find an entity by its ID.

        Parameters
        ----------
        entityID : int
            Entity ID to search for

        Returns
        -------
        IKBEClientEntity | None
            Found entity, or None if not found.

        """

    @abstractmethod
    def getSpaceData(self, key: str) -> str | None:  # noqa: N802
        """Get space data for the specified key.

        Space data is set by the user on the server through setSpaceData.

        Parameters
        ----------
        key : str
            Data key

        Returns
        -------
        str | None
            Value associated with the key, or None if key doesn't exist.

        """
