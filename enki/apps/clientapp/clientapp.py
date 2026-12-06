"""Приложение клиента KBEngine."""

from __future__ import annotations

import collections
import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Literal, override

from enki import default_kbenginexml, msgspec
from enki.apps.clientapp.clients.baseapp_client import (
    BaseappClient,
    BaseappConnectionError,
    BaseappNoResponseError,
)
from enki.apps.clientapp.clients.loginapp_client import (
    LoginappClient,
    LoginappConnectionError,
    LoginappIsNotStartedError,
    LoginappNoResponseError,
)
from enki.apps.clientapp.entity_sub_system.ehelper import EntityHelper
from enki.kbeenum import ComponentType, ServerError
from enki.misc import devonly
from enki.misc.result import Result
from enki.misc.startable import IStartable
from enki.msg.imsg import IClientMsgReceiver

from .msg_handlers import (
    OnCreatedProxiesClientAppHandler,
    OnEntityEnterWorldClientAppHandler,
    OnUpdatePropertysClientAppHandler,
)

if TYPE_CHECKING:
    from enki.apps.clientapp.entity_sub_system.entity_msg_parsers import (
        EntityId,
    )
    from enki.apps.clientapp.entity_sub_system.ientity_serializer import (
        IEntityRPCSerializer,
    )
    from enki.apps.clientapp.layer.thlayer import ThreadedGameLayer
    from enki.kbeentity.entity_descr import EntityDesc
    from enki.kbeenum import ClientType
    from enki.msg.message import Message
    from enki.net.addr import Addr


if TYPE_CHECKING:

    from enki.net.addr import Addr


logger = logging.getLogger(__name__)


class ClientappLoginResult(Result):
    """Результат попытки логина.

    Attributes:
        success: Флаг успешности операции.
        result: Данные результата авторизации.
        text: Текстовое описание результата.

    """

    success: bool
    result: Any  # pyright: ignore[reportExplicitAny]
    text: str = ""


@dataclass
class ClientappCreateAccountResultData:
    """Данные результата создания аккаунта.

    Attributes:
        ret_code: Код результата от сервера (ошибка или успех).
        data: Дополнительные данные ответа сервера.

    """

    ret_code: ServerError
    data: bytes


@dataclass(frozen=True)
class ClientappCreateAccountResult(Result):
    """Результат попытки создания аккаунта.

    Attributes:
        success: Флаг успешности операции.
        result: Данные результата создания аккаунта либо ``None``
            при транспортной ошибке.
        text: Текстовое описание результата.

    """

    success: bool
    result: ClientappCreateAccountResultData | None
    text: str = ""


@dataclass
class ClientappResetPasswordResultData:
    """Данные результата запроса сброса пароля.

    Attributes:
        ret_code: Код результата от сервера (ошибка или успех).

    """

    ret_code: ServerError


@dataclass(frozen=True)
class ClientappResetPasswordResult(Result):
    """Результат попытки сброса пароля аккаунта.

    Attributes:
        success: Флаг успешности операции.
        result: Данные результата сброса пароля либо ``None``
            при транспортной ошибке.
        text: Текстовое описание результата.

    """

    success: bool
    result: ClientappResetPasswordResultData | None
    text: str = ""


class ClientApp(IStartable, IClientMsgReceiver):
    """Приложение клиента KBEngine."""

    def __init__(
        self,
        *,
        loginapp_addr: Addr,
        client_component_type: Literal[
            ComponentType.CLIENT, ComponentType.BOTS, ComponentType.TOOL
        ],
        client_type: ClientType,
        wait_response_seconds: int,
        server_tick_period: float,
        force_login: bool,
        entity_desc_by_uid: dict[int, EntityDesc],
        entity_serializer_cls_by_name: dict[str, type[IEntityRPCSerializer]],
        kbenginexml: default_kbenginexml.root,
    ) -> None:
        """Конструктор.

        Args:
            loginapp_addr: Адрес сервера Loginapp (IP и порт).
            client_component_type: Тип клиента (CLIENT, BOTS или TOOL).
            client_type: Тип клиента (значение из ClientType).
            wait_response_seconds: Время ожидания ответа от сервера в секундах.
            server_tick_period: Частота отправки сигнала onClientActiveTick
                (в секундах)
            force_login: принудительно делать логин (???)
            entity_desc_by_uid - это описание типа (какие есть свойства, методы
                и т.д.),
            entity_serializer_cls_by_name - это нагенеренные игровые сущности (классы),
            kbenginexml: Конфигурация KBEngine (xml), полученная при генерации.

        """
        self._force_login: bool = force_login
        self._server_tick_period: float = server_tick_period

        self._client_component_type: Literal[
            ComponentType.CLIENT, ComponentType.BOTS, ComponentType.TOOL
        ] = client_component_type
        self._client_type: ClientType = client_type

        self._loginapp_client: LoginappClient = LoginappClient(
            loginapp_addr,
            self._client_component_type,
            self._client_type,
            wait_response_seconds,
            server_tick_period,
        )
        self._baseapp_client: BaseappClient | None = None

        self._pending_msgs_by_entity_id: dict[EntityId, list[Message]] = (
            collections.defaultdict(list)
        )

        self._game_layer: ThreadedGameLayer | None = None

        entity_serializer_by_uid = {
            cls.ENTITY_CLS_ID: cls for cls in entity_serializer_cls_by_name.values()
        }

        self._entity_helper = EntityHelper(
            entity_desc_by_uid, entity_serializer_by_uid, kbenginexml
        )

        # OnUpdatePropertysClientAppHandler()

    @property
    def game(self) -> ThreadedGameLayer:
        assert self._game_layer is not None
        return self._game_layer

    def set_game_layer(self, game_layer: ThreadedGameLayer) -> None:
        self._game_layer = game_layer

    def add_pending_msg(self, entity_id: int, msg: Message) -> None:
        self._pending_msgs_by_entity_id[entity_id].append(msg)

    def resend_pending_msgs(self, entity_id: int) -> None:
        if entity_id in self._pending_msgs_by_entity_id:
            logger.debug("There are pending messages. Resend them ...")
            for msg in self._pending_msgs_by_entity_id[entity_id]:
                self.on_receive_msg(msg)
            self._pending_msgs_by_entity_id.pop(entity_id)

    @property
    @override
    def is_started(self) -> bool:
        """Флаг запущен ли экземпляр класса.

        Returns:
            bool: флаг запущен ли экземпляр класса

        """
        if self._baseapp_client is not None:
            return self._baseapp_client.is_started

        return self._loginapp_client.is_started

    @override
    async def start(self) -> Result:
        return await self._loginapp_client.start()

    @override
    def stop(self) -> None:
        """Остановить объект."""
        if self._baseapp_client is not None and self._baseapp_client.is_started:
            self._baseapp_client.stop()
            self._baseapp_client = None

        if self._loginapp_client.is_started:
            self._loginapp_client.stop()

    async def wait_until_stop(self) -> None:
        if self._baseapp_client is not None:
            await self._baseapp_client.wait_until_stop()

        await self._loginapp_client.wait_until_stop()

    @override
    def on_receive_msg(self, msg: Message) -> None:
        """Колбэк на получение сообщения."""
        logger.debug("[%s] %s", self, devonly.func_args_values())
        if msg.id == msgspec.client.onUpdatePropertys.id:
            handler = OnUpdatePropertysClientAppHandler(self._entity_helper, self)
            handler.handle(msg)
        if msg.id == msgspec.client.onCreatedProxies.id:
            handler = OnCreatedProxiesClientAppHandler(self._entity_helper, self)
            handler.handle(msg)
        if msg.id == msgspec.client.onEntityEnterWorld.id:
            handler = OnEntityEnterWorldClientAppHandler(self._entity_helper, self)
            handler.handle(msg)

    @override
    def on_end_receive_msg(self) -> None:
        """Колбэк, что сообщения больше приходить не будут."""
        logger.debug("[%s] %s", self, devonly.func_args_values())

    # [2026-02-21 16:27 burov_alexey@mail.ru]:
    # Если приложение не остановлено и закончилось получение сообщений - это и
    # есть разрыв по ошибке. Этот метод со всеми его колбэками до транспортной
    # библиотеки не нужен.
    @override
    def on_end_receive_msg_by_error(self, err: Any = None) -> None:
        """Колбэк, что сообщения больше приходить не будут из-за ошибки."""
        logger.debug("[%s] %s", self, devonly.func_args_values())

    async def login(  # noqa: PLR0913
        self,
        account_name: str,
        password: str,
        client_data: bytes,
        entitydefs_hash: str,
        force_login: bool,  # noqa: FBT001
        wait_seconds: float,
    ) -> ClientappLoginResult:
        """Авторизоваться в Loginapp и получить адрес Baseapp (Loginapp::login).

        Args:
            account_name: Имя учётной записи.
            password: Пароль.
            client_data: Дополнительные данные клиента.
            entitydefs_hash: Хеш описаний сущностей.
            force_login: Принудительная авторизация (завершает другие сессии).
            wait_seconds: Таймаут ожидания ответа в секундах (по умолчанию 5).

        Returns:
            LoginappLoginResult: Результат авторизации.

        Raises:
            LoginappIsNotStartedError: Если клиент не запущен.
            LoginappConnectionError: Если не удалось отправить сообщение.
            LoginappNoResponseError: Если не получен ответ в течение таймаута.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())

        try:
            loginapp_login_res = await self._loginapp_client.login(
                account_name=account_name,
                password=password,
                client_data=client_data,
                entitydefs_hash=entitydefs_hash,
                force_login=force_login,
                wait_seconds=wait_seconds,
            )
        except (
            LoginappIsNotStartedError,
            LoginappConnectionError,
            LoginappNoResponseError,
        ) as err:
            return ClientappLoginResult(success=False, result=None, text=str(err))

        if not loginapp_login_res.success:
            return ClientappLoginResult(success=False, result=loginapp_login_res.result)

        assert loginapp_login_res.result is not None
        assert loginapp_login_res.result.baseapp_tcp_addr is not None

        # Здесь ClientApp подписывает себя на получение сообщений от Baseapp
        # (в `external_msg_receiver`)
        self._baseapp_client = BaseappClient(
            baseapp_addr=loginapp_login_res.result.baseapp_tcp_addr,
            client_component_type=ComponentType.CLIENT,
            wait_response_seconds=self._loginapp_client.wait_response_seconds,
            server_tick_period=self._loginapp_client.server_tick_period,
            external_msg_receiver=self,
        )
        res = await self._baseapp_client.start()
        if not res.success:
            return ClientappLoginResult(
                success=False,
                result=res.result,  # pyright: ignore[reportAny],
                text=res.text,
            )

        try:
            res = await self._baseapp_client.loginBaseapp(
                account_name=account_name,
                password=password,
            )
        except (BaseappConnectionError, BaseappNoResponseError) as err:
            return ClientappLoginResult(success=False, result=None, text=str(err))

        if not res.success:
            return ClientappLoginResult(success=False, result=res.result, text=res.text)

        return ClientappLoginResult(success=True, result=None)

    async def create_account(
        self,
        account_name: str,
        password: str,
        create_account_data: bytes,
        wait_seconds: float,
    ) -> ClientappCreateAccountResult:
        """Создать аккаунт в Loginapp (Loginapp::reqCreateAccount).

        Args:
            account_name: Имя учётной записи.
            password: Пароль.
            create_account_data: Дополнительные данные для создания аккаунта.
            wait_seconds: Таймаут ожидания ответа в секундах.

        Returns:
            ClientappCreateAccountResult: Результат создания аккаунта.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())

        try:
            create_account_res = await self._loginapp_client.reqCreateAccount(
                username=account_name,
                password=password,
                create_account_data=create_account_data,
                wait_seconds=int(wait_seconds),
            )
        except (
            LoginappIsNotStartedError,
            LoginappConnectionError,
            LoginappNoResponseError,
        ) as err:
            return ClientappCreateAccountResult(
                success=False,
                result=None,
                text=str(err),
            )

        if not create_account_res.success:
            return ClientappCreateAccountResult(
                success=False,
                result=ClientappCreateAccountResultData(
                    ret_code=create_account_res.result.ret_code,
                    data=create_account_res.result.data,
                ),
                text=create_account_res.text,
            )

        return ClientappCreateAccountResult(
            success=create_account_res.success,
            result=ClientappCreateAccountResultData(
                ret_code=create_account_res.result.ret_code,
                data=create_account_res.result.data,
            ),
            text=create_account_res.text,
        )

    async def reset_password(
        self,
        account_name: str,
        wait_seconds: float,
    ) -> ClientappResetPasswordResult:
        """Запросить сброс пароля аккаунта (Loginapp::reqAccountResetPassword).

        Args:
            account_name: Имя учётной записи.
            wait_seconds: Таймаут ожидания ответа в секундах.

        Returns:
            ClientappResetPasswordResult: Результат сброса пароля.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())

        try:
            reset_password_res = await self._loginapp_client.reqAccountResetPassword(
                account_name=account_name,
                wait_seconds=wait_seconds,
            )
        except (
            LoginappIsNotStartedError,
            LoginappConnectionError,
            LoginappNoResponseError,
        ) as err:
            return ClientappResetPasswordResult(
                success=False,
                result=None,
                text=str(err),
            )

        if not reset_password_res.success:
            return ClientappResetPasswordResult(
                success=False,
                result=ClientappResetPasswordResultData(
                    ret_code=reset_password_res.result.ret_code,
                ),
                text=reset_password_res.text,
            )

        return ClientappResetPasswordResult(
            success=reset_password_res.success,
            result=ClientappResetPasswordResultData(
                ret_code=reset_password_res.result.ret_code,
            ),
            text=reset_password_res.text,
        )
