"""Приложение клиента KBEngine.

Приложение запущено в сетевом слое.
"""

from __future__ import annotations

import collections
import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Callable, Literal, cast, override

from enki import default_kbenginexml, msgspec
from enki.apps.clientapp.iclientapp import KBEComponentEnum
from enki.apps.clientapp.netlayer.msg_handlers import (
    Handler,
    OnCreatedProxiesClientAppHandler,
    OnEntityDestroyedClientAppHandler,
    OnEntityEnterSpaceClientAppHandler,
    OnEntityEnterWorldClientAppHandler,
    OnEntityLeaveWorldClientAppHandler,
    OnInitSpaceDataClientAppHandler,
    OnRemoteMethodCallClientAppHandler,
    OnSetEntityPosAndDirClientAppHandler,
    OnUpdatePropertysClientAppHandler,
)
from enki.kbeenum import ComponentType, ServerError
from enki.misc import devonly
from enki.misc.result import Result
from enki.misc.startable import IStartable
from enki.msg.imsg import IClientMsgReceiver
from enki.msg.message import Message

from .clients import (
    NO_RND_UUID,
    BaseappClient,
    BaseappConnectionError,
    BaseappIsNotStartedError,
    BaseappNoConnectionError,
    BaseappNoResponseError,
    LoginappClient,
    LoginappConnectionError,
    LoginappIsNotStartedError,
    LoginappNoResponseError,
    RndUuidType,
)
from .entity_sub_system import EntityHelper

if TYPE_CHECKING:
    from enki.apps.clientapp.iclientapp import IGameLayer
    from enki.kbeentity.entity_descr import EntityDesc
    from enki.kbeenum import ClientType
    from enki.msg.message import Message
    from enki.msg.msg_descr import MsgId
    from enki.net.addr import Addr

    from .entity_sub_system import (
        EntityId,
        IEntityRPCSerializer,
    )


if TYPE_CHECKING:

    from enki.net.addr import Addr


logger = logging.getLogger(__name__)

__all__ = [
    "ClientApp",
    "ClientappBindAccountEmailResult",
    "ClientappBindAccountEmailResultData",
    "ClientappCreateAccountResult",
    "ClientappCreateAccountResultData",
    "ClientappLoginResult",
    "ClientappReloginResult",
    "ClientappReloginResultData",
    "ClientappResetPasswordResult",
    "ClientappResetPasswordResultData",
    "ClientappSetNewPasswordResult",
    "ClientappSetNewPasswordResultData",
]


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


@dataclass
class ClientappReloginResultData:
    """Данные результата релогина в Baseapp.

    Attributes:
        ret_code: Код результата от сервера (ошибка или успех).
        rnd_uuid: Новый ключ сессии аккаунта, выданный сервером.

    """

    ret_code: ServerError
    rnd_uuid: int = 0


@dataclass(frozen=True)
class ClientappReloginResult(Result):
    """Результат попытки релогина в Baseapp.

    Attributes:
        success: Флаг успешности операции.
        result: Данные результата релогина либо ``None`` при транспортной
            ошибке.
        text: Текстовое описание результата.

    """

    success: bool
    result: ClientappReloginResultData | None
    text: str = ""


@dataclass
class ClientappBindAccountEmailResultData:
    """Данные результата привязки email к аккаунту.

    Attributes:
        ret_code: Код результата от сервера (ошибка или успех).

    """

    ret_code: ServerError


@dataclass(frozen=True)
class ClientappBindAccountEmailResult(Result):
    """Результат попытки привязки email к аккаунту.

    Attributes:
        success: Флаг успешности операции.
        result: Данные результата привязки email либо ``None``
            при транспортной ошибке.
        text: Текстовое описание результата.

    """

    success: bool
    result: ClientappBindAccountEmailResultData | None
    text: str = ""


@dataclass
class ClientappSetNewPasswordResultData:
    """Данные результата смены пароля аккаунта.

    Attributes:
        ret_code: Код результата от сервера (ошибка или успех).

    """

    ret_code: ServerError


@dataclass(frozen=True)
class ClientappSetNewPasswordResult(Result):
    """Результат попытки смены пароля аккаунта.

    Attributes:
        success: Флаг успешности операции.
        result: Данные результата смены пароля либо ``None``
            при транспортной ошибке.
        text: Текстовое описание результата.

    """

    success: bool
    result: ClientappSetNewPasswordResultData | None
    text: str = ""


class ClientApp(IStartable, IClientMsgReceiver):
    """Приложение клиента KBEngine."""

    def __init__(  # noqa: PLR0913
        self,
        *,
        loginapp_addr: Addr,
        client_component_type: Literal[
            ComponentType.CLIENT, ComponentType.BOTS, ComponentType.TOOL
        ],
        client_type: ClientType,
        wait_response_seconds: int,
        server_tick_period: float,
        entity_desc_by_uid: dict[int, EntityDesc],
        entity_rpc_serializer: dict[str, type[IEntityRPCSerializer]],
        kbenginexml: default_kbenginexml.root,
    ) -> None:
        """Конструктор.

        Args:
            loginapp_addr: Адрес сервера Loginapp (IP и порт).
            client_component_type: Тип компонента клиента (CLIENT, BOTS или
                TOOL — это типы сервисов/компонентов в рамках архитектуры
                KBEngine).
            client_type: Тип клиента.
            wait_response_seconds: Время ожидания ответа от сервера в секундах.
            server_tick_period: Частота отправки сигнала onClientActiveTick
                (в секундах).
            entity_desc_by_uid: Описание методов и полей сущности и как их
                декодировать.
            entity_rpc_serializer: Сгенерированные сериализаторы
                RPC игровых сущностей (сериализаторы вызова удалённого
                *серверного* метода в KBEngine-сообщение).
            kbenginexml: Данные kbengine.xml в виде python-класса.

        """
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

        self._game_layer: IGameLayer | None = None

        self._entity_helper: EntityHelper = EntityHelper(
            entity_desc_by_uid, entity_rpc_serializer, kbenginexml
        )

        self._handlers: dict[MsgId, Handler] = {
            msgspec.client.onEntityLeaveWorldOptimized.id: OnEntityLeaveWorldClientAppHandler(
                self._entity_helper, app=self
            ),
            msgspec.client.onEntityLeaveWorld.id: OnEntityLeaveWorldClientAppHandler(
                self._entity_helper, app=self
            ),
            msgspec.client.onSetEntityPosAndDir.id: OnSetEntityPosAndDirClientAppHandler(
                self._entity_helper, app=self
            ),
            msgspec.client.onEntityEnterSpace.id: OnEntityEnterSpaceClientAppHandler(
                self._entity_helper, app=self
            ),
            msgspec.client.onEntityDestroyed.id: OnEntityDestroyedClientAppHandler(
                self._entity_helper, app=self
            ),
            msgspec.client.initSpaceData.id: OnInitSpaceDataClientAppHandler(
                self._entity_helper, app=self
            ),
            msgspec.client.onUpdatePropertys.id: OnUpdatePropertysClientAppHandler(
                self._entity_helper, app=self
            ),
            msgspec.client.onCreatedProxies.id: OnCreatedProxiesClientAppHandler(
                self._entity_helper, app=self
            ),
            msgspec.client.onEntityEnterWorld.id: OnEntityEnterWorldClientAppHandler(
                self._entity_helper, app=self
            ),
            msgspec.client.onRemoteMethodCall.id: OnRemoteMethodCallClientAppHandler(
                self._entity_helper, app=self
            ),
        }

    @property
    def entity_uuid(self) -> RndUuidType:
        """Ключ сессии аккаунта (rnd_uuid) на Baseapp.

        Returns:
            RndUuidType: Ключ сессии или NO_RND_UUID, если Baseapp-клиент
                ещё не создан.

        """
        if self._baseapp_client is None:
            return NO_RND_UUID

        return self._baseapp_client.rnd_uuid

    def get_game_layer(self) -> IGameLayer:
        """Вернуть игровой слой.

        Returns:
            IGameLayer: Игровой слой.

        Raises:
            AssertionError: Если игровой слой ещё не установлен.

        """
        assert self._game_layer is not None
        return self._game_layer

    def set_game_layer(self, game_layer: IGameLayer) -> None:
        """Установить игровой слой.

        Args:
            game_layer: Игровой слой.

        """
        self._game_layer = game_layer

    def add_pending_msg(self, entity_id: int, msg: Message) -> None:
        """Добавить сообщение в очередь отложенных для сущности.

        Отложенные сообщения будут отправлены повторно при вызове
        :meth:`resend_pending_msgs`, когда сущность будет готова
        к обработке сообщений.

        Args:
            entity_id: Идентификатор сущности.
            msg: Сообщение, которое нужно отложить.

        """
        self._pending_msgs_by_entity_id[entity_id].append(msg)

    def resend_pending_msgs(self, entity_id: int) -> None:
        """Повторно отправить отложенные сообщения для сущности.

        Все накопленные для сущности сообщения передаются в
        :meth:`on_receive_msg`, после чего очередь для этой сущности
        очищается.

        Args:
            entity_id: Идентификатор сущности.

        """
        if entity_id in self._pending_msgs_by_entity_id:
            logger.debug("There are pending messages. Resend them ...")
            for msg in self._pending_msgs_by_entity_id[entity_id]:
                self.on_receive_msg(msg)
            _ = self._pending_msgs_by_entity_id.pop(entity_id)

    @property
    @override
    def is_started(self) -> bool:
        """Флаг: запущен ли экземпляр класса.

        Returns:
            bool: флаг, запущен ли экземпляр класса.

        """
        if self._baseapp_client is not None:
            return self._baseapp_client.is_started

        return self._loginapp_client.is_started

    @override
    async def start(self) -> Result:
        """Запустить приложение.

        Устанавливает TCP-соединение с Loginapp.

        Returns:
            Result: Результат запуска.

        """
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
        """Ожидание, когда приложение завершит работу."""
        if self._baseapp_client is not None:
            await self._baseapp_client.wait_until_stop()

        await self._loginapp_client.wait_until_stop()

    @override
    def on_receive_msg(self, msg: Message) -> None:
        """Колбэк на получение сообщения.

        Args:
            msg: Полученное сообщение.

        """
        logger.debug("%s: %s", self, devonly.func_args_values())
        handler = self._handlers.get(msg.id)
        if handler is None:
            logger.warning("[%s] There is no message handler for '%s'", self, msg)
            raise NotImplementedError(msg)
            # return

        handler.handle(msg)

    @override
    def on_end_receive_msg(self) -> None:
        """Колбэк, что сообщения больше приходить не будут."""
        logger.debug("%s: %s", self, devonly.func_args_values())

    # [2026-02-21 16:27 burov_alexey@mail.ru]:
    # Если приложение не остановлено и закончилось получение сообщений - это и
    # есть разрыв по ошибке. Этот метод со всеми его колбэками до транспортной
    # библиотеки не нужен.
    @override
    def on_end_receive_msg_by_error(self, err: Any = None) -> None:
        """Колбэк, что сообщения больше приходить не будут из-за ошибки.

        Args:
            err: Ошибка, приведшая к завершению получения сообщений.

        """
        logger.debug("%s: %s", self, devonly.func_args_values())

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
            force_login: Принудительно делать логин (создавать аккаунт, если
                он не существует).
            wait_seconds: Таймаут ожидания ответа в секундах (по умолчанию 5).

        Returns:
            ClientappLoginResult: Результат авторизации.

        Raises:
            LoginappIsNotStartedError: Если клиент не запущен.
            LoginappConnectionError: Если не удалось отправить сообщение.
            LoginappNoResponseError: Если не получен ответ в течение таймаута.

        """
        logger.debug("%s: %s", self, devonly.func_args_values())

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

    async def relogin_baseapp(
        self,
        username: str,
        password: str,
        wait_seconds: float,
    ) -> ClientappReloginResult:
        """Перелогиниться на Baseapp без повторного логина через Loginapp.

        Args:
            username: Имя учётной записи.
            password: Пароль.
            wait_seconds: Таймаут ожидания ответа в секундах.

        Returns:
            ClientappReloginResult: Результат релогина.

        """
        logger.debug("%s: %s", self, devonly.func_args_values())

        if self._baseapp_client is None:
            text = "There is no Baseapp client (login is not performed)"
            logger.warning("%s", text)
            return ClientappReloginResult(success=False, result=None, text=text)

        # Подключаемся другим клиентом
        baseapp_client_2 = BaseappClient(
            baseapp_addr=self._baseapp_client.baseapp_addr,
            client_component_type=self._baseapp_client.client_component_type,
            wait_response_seconds=self._loginapp_client.wait_response_seconds,
            server_tick_period=self._loginapp_client.server_tick_period,
            external_msg_receiver=self,
        )
        start_result = await baseapp_client_2.start()
        if not start_result.success:
            text = f"Cannot connect to Baseapp again ({start_result.text})"
            logger.warning("%s", text)
            return ClientappReloginResult(success=False, result=None, text=text)

        try:
            relogin_res = await baseapp_client_2.reloginBaseapp(
                account_name=username,
                password=password,
                session_key=self._baseapp_client.rnd_uuid,
                entity_id=self._baseapp_client.account_entity_id,
                wait_seconds=int(wait_seconds),
            )
        except (
            BaseappConnectionError,
            BaseappNoResponseError,
            BaseappIsNotStartedError,
            BaseappNoConnectionError,
        ) as err:
            baseapp_client_2.stop()

            return ClientappReloginResult(
                success=False,
                result=None,
                text=str(err),
            )

        assert relogin_res.result is not None

        # Он скорей всего уже сам оставновился после релогина от другого
        # клиента. Но всё же ещё раз его остановим на всякий случай.
        self._baseapp_client.stop()
        self._baseapp_client = baseapp_client_2

        if not relogin_res.success:
            return ClientappReloginResult(
                success=False,
                result=ClientappReloginResultData(
                    ret_code=relogin_res.result.ret_code,
                ),
                text=relogin_res.text,
            )

        return ClientappReloginResult(
            success=True,
            result=ClientappReloginResultData(
                ret_code=relogin_res.result.ret_code,
                rnd_uuid=relogin_res.result.rnd_uuid,
            ),
            text=relogin_res.text,
        )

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
        logger.debug("%s: %s", self, devonly.func_args_values())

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
        logger.debug("%s: %s", self, devonly.func_args_values())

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

    async def bind_account_email(
        self,
        entity_id: int,
        password: str,
        email: str,
        wait_seconds: float,
    ) -> ClientappBindAccountEmailResult:
        """Привязать email к аккаунту (Baseapp::reqAccountBindEmail).

        Args:
            entity_id: Id сущности аккаунта.
            password: Пароль аккаунта.
            email: Привязываемый email.
            wait_seconds: Таймаут ожидания ответа в секундах.

        Returns:
            ClientappBindAccountEmailResult: Результат привязки email.

        """
        logger.debug("%s: %s", self, devonly.func_args_values())

        if self._baseapp_client is None:
            text = "There is no Baseapp client (login is not performed)"
            logger.warning("%s", text)
            return ClientappBindAccountEmailResult(
                success=False, result=None, text=text
            )

        try:
            bind_email_res = await self._baseapp_client.reqAccountBindEmail(
                entity_id=entity_id,
                password=password,
                email=email,
                wait_seconds=int(wait_seconds),
            )
        except (
            BaseappIsNotStartedError,
            BaseappConnectionError,
            BaseappNoConnectionError,
            BaseappNoResponseError,
        ) as err:
            return ClientappBindAccountEmailResult(
                success=False,
                result=None,
                text=str(err),
            )

        assert bind_email_res.result is not None

        if not bind_email_res.success:
            return ClientappBindAccountEmailResult(
                success=False,
                result=ClientappBindAccountEmailResultData(
                    ret_code=bind_email_res.result.ret_code,
                ),
                text=bind_email_res.text,
            )

        return ClientappBindAccountEmailResult(
            success=bind_email_res.success,
            result=ClientappBindAccountEmailResultData(
                ret_code=bind_email_res.result.ret_code,
            ),
            text=bind_email_res.text,
        )

    async def set_new_password(
        self,
        entity_id: int,
        old_password: str,
        new_password: str,
        wait_seconds: float,
    ) -> ClientappSetNewPasswordResult:
        """Сменить пароль аккаунта (Baseapp::reqAccountNewPassword).

        Args:
            entity_id: Id сущности аккаунта.
            old_password: Старый пароль аккаунта.
            new_password: Новый пароль аккаунта.
            wait_seconds: Таймаут ожидания ответа в секундах.

        Returns:
            ClientappSetNewPasswordResult: Результат смены пароля.

        """
        logger.debug("%s: %s", self, devonly.func_args_values())

        if self._baseapp_client is None:
            text = "There is no Baseapp client (login is not performed)"
            logger.warning("%s", text)
            return ClientappSetNewPasswordResult(success=False, result=None, text=text)

        try:
            new_password_res = await self._baseapp_client.reqAccountNewPassword(
                entity_id=entity_id,
                old_password=old_password,
                new_password=new_password,
                wait_seconds=int(wait_seconds),
            )
        except (
            BaseappIsNotStartedError,
            BaseappConnectionError,
            BaseappNoConnectionError,
            BaseappNoResponseError,
        ) as err:
            return ClientappSetNewPasswordResult(
                success=False,
                result=None,
                text=str(err),
            )

        assert new_password_res.result is not None

        if not new_password_res.success:
            return ClientappSetNewPasswordResult(
                success=False,
                result=ClientappSetNewPasswordResultData(
                    ret_code=new_password_res.result.ret_code,
                ),
                text=new_password_res.text,
            )

        return ClientappSetNewPasswordResult(
            success=new_password_res.success,
            result=ClientappSetNewPasswordResultData(
                ret_code=new_password_res.result.ret_code,
            ),
            text=new_password_res.text,
        )

    async def call_entity_remote_method(
        self,
        entity_cls_name: str,
        entity_id: int,
        kbe_component: KBEComponentEnum,
        method_name: str,
        args: tuple[Any, ...],  # pyright: ignore[reportExplicitAny],
    ) -> None:
        """Сериализует вызов в сообщение и отправляет его на Baseapp.

        Args:
            entity_cls_name: Имя класса сущности.
            entity_id: Идентификатор сущности.
            kbe_component: Компонент, которому принадлежит метод
                (BASE или CELL).
            method_name: Имя вызываемого удалённого метода.
            args: Аргументы метода.

        """
        rpc_serializer = self._entity_helper.get_rpc_serializer(entity_cls_name)
        if kbe_component == KBEComponentEnum.BASE:
            method = cast(
                "Callable[..., Message]", getattr(rpc_serializer().base, method_name)
            )
        else:
            method = cast(
                "Callable[..., Message]", getattr(rpc_serializer().cell, method_name)
            )

        msg: Message = method(entity_id, *args)

        if self._baseapp_client is None:
            text = f"There is no Baseapp client, the message cannot be sent ({msg})"
            logger.warning("%s", text)
            return

        res = await self._baseapp_client.send_entity_rpc_msg(msg)
        if not res.success:
            logger.warning(
                "The message is not sent (msg = %s, err = %s)", msg, res.text
            )

    @override
    def __str__(self) -> str:
        return f"{self.__class__.__name__}()"
