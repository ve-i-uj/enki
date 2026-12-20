"""Компонент частично повторяющий функционал KBEngine-компонента Baseapp."""

from __future__ import annotations

import abc
import asyncio
import logging
from asyncio import Future
from pathlib import Path
from typing import TYPE_CHECKING, Generic, TypeVar, override

from enki import msgspec
from enki.apps.clientapp.netlayer.clients.baseapp_client import (
    NO_ENTITY_ID,
    NO_RND_UUID,
    EntityIDType,
    RndUuidType,
)
from enki.kbeenum import ComponentType, ServerError
from enki.kbetype.decoders.basic_data_type_decoders import BLOB, STRING
from enki.kbetype.decoders.custom_decoders import KBEComponentType
from enki.kbetype.pytypes.basic_data_types import (
    KBEBlob,
    KBERowByteData,
    KBEString,
    KBEUInt16,
    KBEUInt64,
)
from enki.misc import devonly
from enki.misc.result import Result
from enki.misc.startable import IStartable
from enki.msg.imsg import IMsgBackChannel, IServerMsgReceiver
from enki.msg.message import Message
from enki.msg.msg_serializer import MessageSerializer
from enki.msg.msg_server import (
    TCPMsgBackChannel,
    TCPMsgServer,
)
from enki.msg_parser.baseapp_msg_parser import (
    HelloMsgParser,
    LoginBaseappMsgParser,
    LogoutBaseappMsgParser,
    OnClientActiveTickMsgParser,
    OnRemoteMethodCallMsgParser,
    ReloginBaseappMsgParser,
    ReqAccountBindEmailMsgParser,
    ReqAccountNewPasswordMsgParser,
)
from enki.msg_parser.client_msg_parser import (
    OnCreatedProxiesMsgParser,
    OnHelloCBParsedMsgData,
    OnReloginBaseappFailedParsedMsgData,
    OnScriptVersionNotMatchParsedMsgData,
    OnVersionNotMatchParsedMsgData,
)
from enki.msgspec import (
    get_comp_msg_specs,
)

if TYPE_CHECKING:
    from enki.msg.msg_descr import (
        CompenentMsgSpecs,
        ComponentMsgSpecById,
    )
    from enki.net.addr import Addr

logger = logging.getLogger(__name__)


class BaseappMock(IStartable, IServerMsgReceiver[IMsgBackChannel]):
    """Компонент частично повторяющий функционал KBEngine-компонента Baseapp."""

    def __init__(
        self,
        tcp_addr: Addr,
        kbe_version: str,
        assets_version: str,
        account_name: str,
        password: str,
        protocol_md5: str,
        entity_def_md5: str,
    ) -> None:
        """Конструктор KBEngine-компонента Baseapp.

        Args:
            tcp_addr (Addr): адрес приёма TCP-подключений
            kbe_version (str): версия KBEngine
            assets_version (str): версия ассетов (скриптов)
            account_name (str): имя аккаунта
            password (str): пароль аккаунта
            protocol_md5 (str): MD5 протокола
            entity_def_md5 (str): MD5 определений сущностей

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())

        self._server_is_running: Future[None] | None = None

        self._tcp_addr: Addr = tcp_addr

        msg_spec_by_id: ComponentMsgSpecById = get_comp_msg_specs(ComponentType.BASEAPP)
        comp_msg_specs: CompenentMsgSpecs = {
            ComponentType.CLIENT: get_comp_msg_specs(ComponentType.CLIENT)
        }
        # Сервер для обслуживания соединений.
        self._tcp_server: TCPMsgServer = TCPMsgServer(
            self._tcp_addr,
            msg_spec_by_id,
            msg_receiver=self,
            comp_msg_specs=comp_msg_specs,
        )

        # Обработчики сообщений
        self._handlers: dict[int, _BaseappHandler] = {
            msgspec.baseapp.onClientActiveTick.id: _BaseappOnClientActiveTickHandler(
                self
            ),
            msgspec.baseapp.loginBaseapp.id: _BaseappLoginBaseappHandler(self),
            msgspec.baseapp.reloginBaseapp.id: _BaseappReloginBaseappHandler(self),
            msgspec.baseapp.logoutBaseapp.id: _BaseappLogoutBaseappHandler(self),
            msgspec.baseapp.hello.id: _BaseappHelloHandler(self),
            msgspec.baseapp.importClientEntityDef.id: _BaseappImportClientEntityDefHandler(
                self
            ),
            msgspec.baseapp.reqAccountBindEmail.id: _BaseappReqAccountBindEmailHandler(
                self
            ),
            msgspec.baseapp.reqAccountNewPassword.id: _BaseappReqAccountNewPasswordHandler(
                self
            ),
            msgspec.baseapp.onRemoteMethodCall.id: _BaseappOnRemoteMethodCallHandler(
                self
            ),
        }

        logger.info("[%s] Initialized", self)

        self._kbe_version: KBEString = KBEString(kbe_version)
        self._assets_version: KBEString = KBEString(assets_version)
        self._assets_version = KBEString("0.1.0")
        self._protocol_md5: KBEString = KBEString(protocol_md5)
        self._entity_def_md5: KBEString = KBEString(entity_def_md5)
        self._componentType: KBEComponentType = KBEComponentType(
            ComponentType.BASEAPP.value
        )

        self._account_name: str = account_name
        self._password: str = password

        self._account_entity_id: EntityIDType = NO_ENTITY_ID
        self._rnd_uuid: RndUuidType = NO_RND_UUID

    @property
    def account_entity_id(self) -> EntityIDType:
        """Идентификатор сущности аккаунта."""
        return self._account_entity_id

    @account_entity_id.setter
    def account_entity_id(self, value: EntityIDType) -> None:
        """Установить идентификатор сущности аккаунта."""
        self._account_entity_id = value

    @property
    def rnd_uuid(self) -> RndUuidType:
        """Ключ сессии аккаунта."""
        return self._rnd_uuid

    @property
    def account_name(self) -> str:
        """Получить имя аккаунта."""
        return self._account_name

    @account_name.setter
    def account_name(self, value: str) -> None:
        """Установить имя аккаунта."""
        self._account_name = KBEString(value)

    @property
    def password(self) -> str:
        """Получить пароль."""
        return self._password

    @password.setter
    def password(self, value: str) -> None:
        """Установить пароль."""
        self._password = KBEString(value)

    @property
    def kbe_version(self) -> KBEString:
        """Получить версию KBEngine."""
        return self._kbe_version

    @property
    def assets_version(self) -> KBEString:
        """Получить версию ассетов (скриптов)."""
        return self._assets_version

    @property
    def protocol_md5(self) -> KBEString:
        """Получить MD5 протокола."""
        return self._protocol_md5

    @protocol_md5.setter
    def protocol_md5(self, value: KBEString) -> None:
        """Установить MD5 протокола."""
        self._protocol_md5 = value

    @property
    def entity_def_md5(self) -> KBEString:
        """Получить MD5 определений сущностей."""
        return self._entity_def_md5

    @entity_def_md5.setter
    def entity_def_md5(self, value: KBEString) -> None:
        """Установить MD5 определений сущностей."""
        self._entity_def_md5 = value

    @property
    def componentType(self) -> KBEComponentType:  # noqa: N802
        """Получить тип компонента (только чтение)."""
        return self._componentType

    @property
    def tcp_addr(self) -> Addr:
        """Получить адрес приёма TCP-подключений."""
        return self._tcp_addr

    async def wait_until_stop(self) -> None:
        """Ожидание, когда сервер завершит работу.

        Returns:
            Future: фюче-объект, показывающий работает ли серевер

        """
        if self._server_is_running is None:
            return

        await self._server_is_running

    @override
    async def start(self) -> Result:
        """Запустить компонент BaseappMock.

        Returns:
            Result: результат запуска компонента

        """
        logger.debug("[%s] ", self)
        res = await self._tcp_server.start()
        if not res.success:
            return res

        # Переменная, что сервер запущен
        self._server_is_running = Future()

        logger.info("[%s] Started", self)
        return Result(success=True, result=None)

    @override
    def stop(self) -> None:
        """Остановить компонент."""
        if not self.is_started:
            return

        self._tcp_server.stop()

        if self._server_is_running is not None:
            self._server_is_running.set_result(None)

    @property
    @override
    def is_started(self) -> bool:
        """Флаг запущен ли Baseapp.

        Returns:
            bool: Флаг запущен ли Baseapp

        """
        return (
            self._server_is_running is not None and not self._server_is_running.done()
        )

    @override
    def on_receive_msg(self, msg: Message, back_channel: IMsgBackChannel) -> None:
        """Колбэк на полученное сообщение.

        Args:
            msg (Message): полученное сервером сообщение
            back_channel (IMsgBackChannel): канал обратной связи

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())

        handler = self._handlers.get(msg.id)
        if handler is None:
            logger.warning("[%s] There is no handler for the message %s", self, msg.id)
            raise NotImplementedError

        asyncio.create_task(handler.handle(msg, back_channel))  # noqa: RUF006

    @override
    def __str__(self) -> str:
        return f"{self.__class__.__name__}()"


_T_IMsgBackChannel = TypeVar("_T_IMsgBackChannel", bound=IMsgBackChannel)


class _BaseappHandler(abc.ABC, Generic[_T_IMsgBackChannel]):
    """Абстрактный класс для обработчика сообщения компонента Baseapp."""

    def __init__(self, app: BaseappMock) -> None:
        """Конструктор.

        Args:
            app (BaseappMock): компонент Baseapp, которому принадлежит обработчик

        """
        self._app: BaseappMock = app

    @abc.abstractmethod
    async def handle(self, msg: Message, back_channel: _T_IMsgBackChannel) -> None:
        """Обработать сообщение.

        Args:
            msg (Message): обрабатываемое сообщение
            back_channel (_T_IMsgBackChannel): канал обратной связи

        """

    @override
    def __str__(self) -> str:
        return f"{self.__class__.__name__}()"

    __repr__ = __str__  # pyright: ignore[reportUnannotatedClassAttribute]


class _BaseappLoginBaseappHandler(_BaseappHandler[TCPMsgBackChannel]):
    """Обработчик для сообщения Baseapp::loginBaseapp."""

    def __init__(self, app: BaseappMock) -> None:
        """Конструктор.

        Args:
            app (BaseappMock): компонент Baseapp, которому принадлежит обработчик

        """
        super().__init__(app)

    @override
    async def handle(self, msg: Message, back_channel: TCPMsgBackChannel) -> None:
        """Обработать сообщение Baseapp::loginBaseapp.

        Args:
            msg (Message): сообщение Baseapp::loginBaseapp
            back_channel (TCPMsgBackChannel): канал обратной связи

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())

        # Парсим входящее сообщение
        req_res = LoginBaseappMsgParser().parse(msg)
        if not req_res.success:
            logger.warning(
                "[%s] The message '%s' is not parsed. Reason: '%s'",
                msg,
                self,
                req_res.text,
            )
            return

        req_pd = req_res.result
        assert req_pd is not None

        # Валидация данных
        if not req_pd.account_name:
            logger.debug(
                "[%s] Account name cannot be empty (client = %s)",
                self,
                back_channel.conn_info.client_addr,
            )

            # Формируем данные для ответа
            data = b""
            data += STRING.encode(KBEString(""))
            data += BLOB.encode(KBEBlob(b""))

            resp_msg = Message.create(
                msgspec.client.onLoginBaseappFailed,
                (
                    KBEUInt16(ServerError.NAME.value),  # Код ошибки
                    KBEBlob(data),  # Данные ответа
                ),
            )
            _ = await back_channel.send_msg(resp_msg)
            return

        # Успешный логин
        logger.info(
            "[%s] Account '%s' logged in successfully to Baseapp",
            self,
            req_pd.account_name,
        )

        serializer = MessageSerializer.get_serializer(ComponentType.CLIENT)

        # Дальше посыпятся onUpdatePropertys и onCreatedProxies (и другие, если
        # сразу в мире появляется)

        # В KBEngine сперва отправляется onUpdatePropertys
        data = b"\xff\x01\x0e\x00\xf3\x00\x00\x00\x00\x04\x02\x00\x00\x00\x00\x00\x00\x00\xf8\x01\x14\x00\x00\x00\x07\x00\xf98\xfeb\xf3\x00\x00\x00Account\x00"
        onUpdatePropertys_msg = serializer.deserialize(memoryview(data))[0]
        assert onUpdatePropertys_msg is not None

        _ = await back_channel.send_msg(onUpdatePropertys_msg)

        data = b"\xf8\x01\x14\x00\x00\x00\x07\x00\xf98\xfeb\xf3\x00\x00\x00Account\x00"
        onCreatedProxies_msg = serializer.deserialize(memoryview(data))[0]
        assert onCreatedProxies_msg is not None

        _ = await back_channel.send_msg(onCreatedProxies_msg)

        res = OnCreatedProxiesMsgParser().parse(onCreatedProxies_msg)
        assert res.result is not None
        self._app.account_entity_id = EntityIDType(res.result.entity_id)

    @override
    def __str__(self) -> str:
        return f"{self.__class__.__name__}()"

    __repr__ = __str__  # pyright: ignore[reportUnannotatedClassAttribute]


class _BaseappImportClientEntityDefHandler(_BaseappHandler[TCPMsgBackChannel]):
    """Обработчик для сообщения Baseapp::importClientEntityDef."""

    def __init__(self, app: BaseappMock) -> None:
        """Конструктор.

        Args:
            app (BaseappMock): компонент Baseapp, которому принадлежит обработчик

        """
        super().__init__(app)

    @override
    async def handle(self, msg: Message, back_channel: TCPMsgBackChannel) -> None:
        """Обработать сообщение Baseapp::importClientEntityDef.

        Args:
            msg (Message): сообщение Baseapp::importClientEntityDef
            back_channel (TCPMsgBackChannel): канал обратной связи

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())

        # Данные ответного сообщения Client::onImportClientEntityDef
        module_dir = Path(__file__).resolve().parent
        with (module_dir / "data" / "onImportClientEntityDef.data").open("rb") as fh:
            response_data = fh.read()
        # Создаем сообщение Client::onImportClientEntityDef
        # Предполагается, что ID этого сообщения определен в msgspec.client
        resp_msg = Message.create(
            msgspec.client.onImportClientEntityDef,
            (KBERowByteData(response_data),),
        )

        # Отправляем ответ
        _ = await back_channel.send_msg_content(resp_msg)

        logger.info(
            "[%s] Sent Client::onImportClientEntityDef to client %s",
            self,
            back_channel.conn_info.client_addr,
        )

    @override
    def __str__(self) -> str:
        return f"{self.__class__.__name__}()"

    __repr__ = __str__  # pyright: ignore[reportUnannotatedClassAttribute]


class _BaseappOnClientActiveTickHandler(_BaseappHandler[TCPMsgBackChannel]):
    """Обработчик для сообщения Baseapp::onClientActiveTick.

    Подтверждение, что клиент живой.
    """

    @override
    async def handle(self, msg: Message, back_channel: TCPMsgBackChannel) -> None:
        """Обработать сообщение Baseapp::onClientActiveTick.

        Args:
            msg (Message): сообщение Baseapp::onClientActiveTick
            back_channel (TCPMsgBackChannel): канал обратной связи

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())

        req_res = OnClientActiveTickMsgParser().parse(msg)
        req_pd = req_res.result
        assert req_pd is not None

        resp_msg = Message.create(msgspec.client.onAppActiveTickCB, ())
        _ = await back_channel.send_msg(resp_msg)


class _BaseappHelloHandler(_BaseappHandler[TCPMsgBackChannel]):
    """Обработчик для сообщения Baseapp::hello.

    Используется для проверки живой компонент или нет.
    """

    @override
    async def handle(self, msg: Message, back_channel: TCPMsgBackChannel) -> None:
        """Обработать сообщение Baseapp::hello.

        Args:
            msg (Message): сообщение Baseapp::hello
            back_channel (TCPMsgBackChannel): канал обратной связи

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())

        res = HelloMsgParser().parse(msg)
        if not res.success:
            logger.warning(
                "[%s] The message '%s' is not parsed. Reason: '%s'",
                msg,
                self,
                res.text,
            )
            return

        req_pd = res.result
        assert req_pd is not None

        if req_pd.server_version != self._app.kbe_version:
            logger.debug(
                "[%s] KBE Version is not match (client version = %s, server version = %s)",
                self,
                req_pd.server_version,
                self._app.kbe_version,
            )
            version_not_match_pd = OnVersionNotMatchParsedMsgData(
                kbe_version=self._app.kbe_version
            )
            resp_msg = Message.create(
                msgspec.client.onVersionNotMatch,
                version_not_match_pd.get_values(),
            )
            _ = await back_channel.send_msg(resp_msg)
            return

        if req_pd.assets_version != self._app.assets_version:
            logger.debug(
                "[%s] Assets (scripts) version is not match (client version = %s, server version = %s)",
                self,
                req_pd.assets_version,
                self._app.assets_version,
            )
            assets_version_not_match_pd = OnScriptVersionNotMatchParsedMsgData(
                assets_version=self._app.assets_version
            )
            resp_msg = Message.create(
                msgspec.client.onScriptVersionNotMatch,
                assets_version_not_match_pd.get_values(),
            )
            _ = await back_channel.send_msg(resp_msg)
            return

        pd = OnHelloCBParsedMsgData(
            kbe_version=self._app.kbe_version,
            assets_version=self._app.assets_version,
            protocol_md5=self._app.protocol_md5,
            entity_def_md5=self._app.entity_def_md5,
            componentType=self._app.componentType,
        )
        resp_msg = Message.create(msgspec.client.onHelloCB, pd.get_values())
        _ = await back_channel.send_msg(resp_msg)


class _BaseappReqAccountBindEmailHandler(_BaseappHandler[TCPMsgBackChannel]):
    """Обработчик для сообщения Baseapp::reqAccountBindEmail.

    В моке на любой корректный запрос отвечаем успехом. Проверки
    существования аккаунта/валидности email — не проводим: цель мока —
    проверять интеграцию клиента с протоколом, а не бизнес-логику.
    """

    @override
    async def handle(self, msg: Message, back_channel: TCPMsgBackChannel) -> None:
        """Обработать сообщение Baseapp::reqAccountBindEmail.

        Args:
            msg (Message): сообщение Baseapp::reqAccountBindEmail
            back_channel (TCPMsgBackChannel): канал обратной связи

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())

        res = ReqAccountBindEmailMsgParser().parse(msg)
        if not res.success:
            logger.warning(
                "[%s] The message '%s' is not parsed. Reason: '%s'",
                msg,
                self,
                res.text,
            )
            return

        req_pd = res.result
        assert req_pd is not None

        if self._app.account_entity_id == NO_ENTITY_ID:
            # На настоящем сервере в логах будет
            # Baseapp::reqAccountBindEmail: can't found entity:0.
            logger.warning(
                "[%s] Baseapp::reqAccountBindEmail: can't found entity:0.", self
            )
            return

        resp_msg = Message.create(
            msgspec.client.onReqAccountBindEmailCB,
            (KBEUInt16(ServerError.SUCCESS.value),),
        )
        _ = await back_channel.send_msg(resp_msg)

        logger.info(
            "[%s] Sent Client::onReqAccountBindEmailCB to client %s",
            self,
            back_channel.conn_info.client_addr,
        )

    @override
    def __str__(self) -> str:
        return f"{self.__class__.__name__}()"

    __repr__ = __str__  # pyright: ignore[reportUnannotatedClassAttribute]


class _BaseappReqAccountNewPasswordHandler(_BaseappHandler[TCPMsgBackChannel]):
    """Обработчик для сообщения Baseapp::reqAccountNewPassword.

    В моке на любой корректный запрос отвечаем успехом. Проверки
    совпадения старого пароля — не проводим: цель мока — проверять
    интеграцию клиента с протоколом, а не бизнес-логику.
    """

    @override
    async def handle(self, msg: Message, back_channel: TCPMsgBackChannel) -> None:
        """Обработать сообщение Baseapp::reqAccountNewPassword.

        Args:
            msg (Message): сообщение Baseapp::reqAccountNewPassword
            back_channel (TCPMsgBackChannel): канал обратной связи

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())

        res = ReqAccountNewPasswordMsgParser().parse(msg)
        if not res.success:
            logger.warning(
                "[%s] The message '%s' is not parsed. Reason: '%s'",
                msg,
                self,
                res.text,
            )
            return

        req_pd = res.result
        assert req_pd is not None

        if self._app.account_entity_id == NO_ENTITY_ID:
            # На настоящем сервере в логах будет
            # Baseapp::reqAccountNewPassword: can't found entity:0.
            logger.warning(
                "[%s] Baseapp::reqAccountNewPassword: can't found entity:0.", self
            )
            return

        resp_msg = Message.create(
            msgspec.client.onReqAccountNewPasswordCB,
            (KBEUInt16(ServerError.SUCCESS.value),),
        )
        _ = await back_channel.send_msg(resp_msg)

        logger.info(
            "[%s] Sent Client::onReqAccountNewPasswordCB to client %s",
            self,
            back_channel.conn_info.client_addr,
        )

    @override
    def __str__(self) -> str:
        return f"{self.__class__.__name__}()"

    __repr__ = __str__  # pyright: ignore[reportUnannotatedClassAttribute]


class _BaseappLogoutBaseappHandler(_BaseappHandler[TCPMsgBackChannel]):
    """Обработчик для сообщения Baseapp::logoutBaseapp.

    В KBEngine на logoutBaseapp сервер не отвечает клиенту — сообщение
    является «fire-and-forget». Мок лишь фиксирует факт разлогина
    (сбрасывает account_entity_id), ничего не отправляя обратно.
    """

    @override
    async def handle(self, msg: Message, back_channel: TCPMsgBackChannel) -> None:
        """Обработать сообщение Baseapp::logoutBaseapp.

        Args:
            msg (Message): сообщение Baseapp::logoutBaseapp
            back_channel (TCPMsgBackChannel): канал обратной связи

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())

        res = LogoutBaseappMsgParser().parse(msg)
        if not res.success:
            logger.warning(
                "[%s] The message '%s' is not parsed. Reason: '%s'",
                msg,
                self,
                res.text,
            )
            return

        if self._app.account_entity_id == NO_ENTITY_ID:
            # На настоящем сервере в логах будет
            # Baseapp::logoutBaseapp: key=0, entityID=0.
            logger.warning("[%s] Baseapp::logoutBaseapp: key=0, entityID=0.", self)
            return

        req_pd = res.result
        assert req_pd is not None

        logger.info(
            "[%s] Account logged out from Baseapp (entity_id = %s, key = %s, client = %s)",
            self,
            req_pd.entity_id,
            req_pd.key,
            back_channel.conn_info.client_addr,
        )

        back_channel.close()
        # На настоящем сервере после logout аккаунта больше нет
        self._app.account_entity_id = NO_ENTITY_ID

    @override
    def __str__(self) -> str:
        return f"{self.__class__.__name__}()"

    __repr__ = __str__  # pyright: ignore[reportUnannotatedClassAttribute]


class _BaseappReloginBaseappHandler(_BaseappHandler[TCPMsgBackChannel]):
    """Обработчик для сообщения Baseapp::reloginBaseapp.

    В KBEngine на успешный релогин сервер отвечает
    Client::onReloginBaseappSuccessfully с новым rndUUID, а затем
    продолжает синхронизацию состояния (Client::onUpdatePropertys,
    Client::onCreatedProxies). Если сущности с таким entityID нет —
    Client::onReloginBaseappFailed с кодом ошибки.

    Мок отвечает по тому же контракту: успех — если у мока уже
    «есть» залогиненный аккаунт (account_entity_id != 0), иначе —
    ошибочный ответ.
    """

    @override
    async def handle(self, msg: Message, back_channel: TCPMsgBackChannel) -> None:
        """Обработать сообщение Baseapp::reloginBaseapp.

        Args:
            msg (Message): сообщение Baseapp::reloginBaseapp
            back_channel (TCPMsgBackChannel): канал обратной связи

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())

        res = ReloginBaseappMsgParser().parse(msg)
        if not res.success:
            logger.warning(
                "[%s] The message '%s' is not parsed. Reason: '%s'",
                msg,
                self,
                res.text,
            )
            return

        req_pd = res.result
        assert req_pd is not None

        # На настоящем сервере: если entityID не найден — failed
        if req_pd.entity_id == NO_ENTITY_ID or req_pd.key == NO_RND_UUID:
            logger.warning(
                "[%s] Baseapp::reloginBaseapp: can't found entity:%s.",
                self,
                req_pd.entity_id,
            )
            err_pd = OnReloginBaseappFailedParsedMsgData(
                retCode=KBEUInt16(ServerError.ILLEGAL_LOGIN.value),
            )
            resp_msg = Message.create(
                msgspec.client.onReloginBaseappFailed,
                err_pd.get_values(),
            )
            _ = await back_channel.send_msg(resp_msg)
            return

        new_rnd_uuid = self._app.rnd_uuid

        logger.info(
            "[%s] Account '%s' relogged to Baseapp (entity_id = %s, rnd_uuid = %s)",
            self,
            req_pd.account_name,
            req_pd.entity_id,
            new_rnd_uuid,
        )

        resp_msg = Message.create(
            msgspec.client.onReloginBaseappSuccessfully,
            (KBEUInt64(new_rnd_uuid),),
        )
        _ = await back_channel.send_msg(resp_msg)

        # Дальше сервер присылает обновление сущности (как при логине).
        serializer = MessageSerializer.get_serializer(ComponentType.CLIENT)
        data = b"\xff\x01\x0e\x00\xf3\x00\x00\x00\x00\x04\x02\x00\x00\x00\x00\x00\x00\x00\xf8\x01\x14\x00\x00\x00\x07\x00\xf98\xfeb\xf3\x00\x00\x00Account\x00"
        onUpdatePropertys_msg = serializer.deserialize(memoryview(data))[0]
        assert onUpdatePropertys_msg is not None
        _ = await back_channel.send_msg(onUpdatePropertys_msg)

        data = b"\xf8\x01\x14\x00\x00\x00\x07\x00\xf98\xfeb\xf3\x00\x00\x00Account\x00"
        onCreatedProxies_msg = serializer.deserialize(memoryview(data))[0]
        assert onCreatedProxies_msg is not None
        _ = await back_channel.send_msg(onCreatedProxies_msg)

    @override
    def __str__(self) -> str:
        return f"{self.__class__.__name__}()"

    __repr__ = __str__  # pyright: ignore[reportUnannotatedClassAttribute]


class _BaseappOnRemoteMethodCallHandler(_BaseappHandler[TCPMsgBackChannel]):
    """Обработчик для сообщения Entity::onRemoteMethodCall.

    Мок на любое корректное сообщение отвечает фиксированным
    Client::onRemoteMethodCall. Содержимое ответа — заранее
    подготовленные байты, имитирующие ответ удалённого вызова метода.
    """

    @override
    async def handle(self, msg: Message, back_channel: TCPMsgBackChannel) -> None:
        """Обработать сообщение Entity::onRemoteMethodCall.

        Args:
            msg (Message): сообщение Entity::onRemoteMethodCall
            back_channel (TCPMsgBackChannel): канал обратной связи

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())

        res = OnRemoteMethodCallMsgParser().parse(msg)
        if not res.success:
            logger.warning(
                "[%s] The message '%s' is not parsed. Reason: '%s'",
                msg,
                self,
                res.text,
            )
            return

        req_pd = res.result
        assert req_pd is not None

        logger.info(
            "[%s] Entity::onRemoteMethodCall received from client %s",
            self,
            back_channel.conn_info.client_addr,
        )

        serializer = MessageSerializer.get_serializer(ComponentType.CLIENT)

        if req_pd.entity_method_id == 10001:
            # Это reqAvatarList и ответ будет onReqAvatarList.
            # Здесь сразу есть аватар в ответе.
            resp_data = b"\xfa\x01,\x00\xf3\x00\x00\x00\x00\x03\x01\x00\x00\x004\x00\x00\x00\x00\x00\x00\x00\r\x00\x00\x00test_bot_2147\x01\x01\x00\x01\x01\x00\x00\x001"
            resp_msg = serializer.deserialize(memoryview(resp_data))[0]
            assert resp_msg is not None

            _ = await back_channel.send_msg(resp_msg)

            return

        if req_pd.entity_method_id == 10002:
            # Это reqCreateAvatar и ответ будет onCreateAvatarResult
            resp_data = b"\xfa\x01(\x00\xf3\x00\x00\x00\x00\x01\x003\x00\x00\x00\x00\x00\x00\x00\r\x00\x00\x00test_bot_2145\x01\x01\x00\x00\x00\x00\x00\x00"
            resp_msg = serializer.deserialize(memoryview(resp_data))[0]
            assert resp_msg is not None

            _ = await back_channel.send_msg(resp_msg)

            return

        if req_pd.entity_method_id == 10004:
            # Это selectAvatarGame . Аватар появляется в мире и появляются сущности
            # 1) onUpdatePropertys (l=0x08 0x00...) — data целиком
            resp_data = (
                b"\xff\x01\x0e\x00\xf3\x00\x00\x00\x00\x048\x00\x00\x00\x00\x00\x00\x00"
            )
            resp_msg = serializer.deserialize(memoryview(resp_data))[0]
            assert resp_msg is not None
            _ = await back_channel.send_msg(resp_msg)

            # 2) onEntityDestroyed
            resp_data = b"\x00\x02\xf3\x00\x00\x00"
            resp_msg = serializer.deserialize(memoryview(resp_data))[0]
            assert resp_msg is not None
            _ = await back_channel.send_msg(resp_msg)

            # 3) onUpdatePropertys (n=0x08 0x07, n=0x09 0x07) — data целиком
            resp_data = (
                b"\xff\x01 \x00n\x08\x00\x00\x00\x08\x07\x00\x00\x00n\x08\x00\x00"
                b"\x03\x00\x00\x00\x00\t\x07\x00\x00\x00n\x08\x00\x00\x03\x00\x00\x00"
            )
            resp_msg = serializer.deserialize(memoryview(resp_data))[0]
            assert resp_msg is not None
            _ = await back_channel.send_msg(resp_msg)

            # 4) onCreatedProxies
            resp_data = (
                b"\xf8\x01\x13\x00\x00\x00[\xc6\xbf\xe1'kn\x08\x00\x00Avatar\x00"
            )
            resp_msg = serializer.deserialize(memoryview(resp_data))[0]
            assert resp_msg is not None
            _ = await back_channel.send_msg(resp_msg)

            # 5) onUpdatePropertys (большой пакет n=0x03) — data целиком
            resp_data = b"\xff\x01\xb7\x00n\x08\x00\x00\x00\x03\x01\x00\x00\x00\x00\x01\x81\xe5@D\x83\x00SC3#BD\x00\x02\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x04\x00\x00\x00\x00\x00\x05\x00\x00\x00\x00\x00\x06\x00\x00\x00\x00\x00\x07\x00\x00\x00\x00\x00\x08\x07\x00\x00\x00n\x08\x00\x00\x03\x00\x02\x00\x08\x04\xe9\x03\x00\x00\x08\x05\xc8\x01\x00\x00\x00\n\x07\x00\x00\x00n\x08\x00\x00\x04\x00\x02\x00\n\x04\xe9\x03\x00\x00\n\x05x\x03\x00\x00\x00\x0b\x00\x00\x00\x00\x00\x0c\x01\x00\x00\r\x81J]\x05\x00\x0e\x01\x00\x0f<\x00\x10\r\x00\x00\x00test_bot_2156\x00\x11\x00\x00\x00\x12\x01\x00\x00\x00\x00\x13\x00\x00\x14\x00\x00\x15\x00\x00\x00\x00\x00\x16\x00\x00\x00\x00"
            while resp_data:
                resp_msg, data_tail = serializer.deserialize(memoryview(resp_data))
                assert resp_msg is not None
                _ = await back_channel.send_msg(resp_msg)
                resp_data = data_tail.tobytes()

            # 6) onRemoteMethodCall — полный data из лога (склеенный пакет)
            resp_data = b"\xfa\x01\n\x00n\x08\x00\x00\n\x01\t\x03\x00\x00\xff\x01 \x00n\x08\x00\x00\x00\x01\x81\xe5@D\x83\x00SC3#BD\x00\x02\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\xfb\x01\x06\x00n\x08\x00\x00\x02\x00"
            while resp_data:
                resp_msg, data_tail = serializer.deserialize(memoryview(resp_data))
                assert resp_msg is not None
                _ = await back_channel.send_msg(resp_msg)
                resp_data = data_tail.tobytes()

            # 7) onUpdatePropertys — полный data из лога (склеенный пакет)
            resp_data = (
                b"\xff\x01 \x00n\x08\x00\x00\x00\x01\x81\xe5@D\x83\x00SC3#BD"
                b"\x00\x02\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00"
                b"\xfb\x01\x06\x00n\x08\x00\x00\x02\x00"
            )
            while resp_data:
                resp_msg, data_tail = serializer.deserialize(memoryview(resp_data))
                assert resp_msg is not None
                _ = await back_channel.send_msg(resp_msg)
                resp_data = data_tail.tobytes()

            # 8) onEntityEnterWorld — полный data
            resp_data = b"\xfb\x01\x06\x00n\x08\x00\x00\x02\x00"
            resp_msg = serializer.deserialize(memoryview(resp_data))[0]
            assert resp_msg is not None
            _ = await back_channel.send_msg(resp_msg)

            # 9) onUpdatePropertys (0x05)
            resp_data = b"\xff\x01\n\x00n\x08\x00\x00\x00\x05d\x00\x00\x00"
            resp_msg = serializer.deserialize(memoryview(resp_data))[0]
            assert resp_msg is not None
            _ = await back_channel.send_msg(resp_msg)

            # 10) onUpdatePropertys (0x07)
            resp_data = b"\xff\x01\n\x00n\x08\x00\x00\x00\x07d\x00\x00\x00"
            resp_msg = serializer.deserialize(memoryview(resp_data))[0]
            assert resp_msg is not None
            _ = await back_channel.send_msg(resp_msg)

            # 11) onUpdatePropertys (0x04)
            resp_data = b"\xff\x01\n\x00n\x08\x00\x00\x00\x04d\x00\x00\x00"
            resp_msg = serializer.deserialize(memoryview(resp_data))[0]
            assert resp_msg is not None
            _ = await back_channel.send_msg(resp_msg)

            # 12) onUpdatePropertys (0x06)
            resp_data = b"\xff\x01\n\x00n\x08\x00\x00\x00\x06d\x00\x00\x00"
            resp_msg = serializer.deserialize(memoryview(resp_data))[0]
            assert resp_msg is not None
            _ = await back_channel.send_msg(resp_msg)

            # 13) onRemoteMethodCall — полный data из лога (склеенный: 3 пакета + initSpaceData-хвост)
            resp_data = (
                b"\xfa\x01\n\x00n\x08\x00\x00\x08\x01o\x00\x00\x00"
                b"\xfa\x01\n\x00n\x08\x00\x00\x08\x01o\x00\x00\x00"
                b"\xfa\x01\n\x00n\x08\x00\x00\n\x01x\x03\x00\x00"
                b"A\x00\x1f\x00\x01\x00\x00\x00_mapping\x00spaces/xinshoucun\x00"
            )
            while resp_data:
                resp_msg, data_tail = serializer.deserialize(memoryview(resp_data))
                assert resp_msg is not None
                _ = await back_channel.send_msg(resp_msg)
                resp_data = data_tail.tobytes()

            # 14) onRemoteMethodCall — полный data (тот же склеенный, второй лог-запись)
            resp_data = (
                b"\xfa\x01\n\x00n\x08\x00\x00\x08\x01o\x00\x00\x00"
                b"\xfa\x01\n\x00n\x08\x00\x00\n\x01x\x03\x00\x00"
                b"A\x00\x1f\x00\x01\x00\x00\x00_mapping\x00spaces/xinshoucun\x00"
            )
            while resp_data:
                resp_msg, data_tail = serializer.deserialize(memoryview(resp_data))
                assert resp_msg is not None
                _ = await back_channel.send_msg(resp_msg)
                resp_data = data_tail.tobytes()

            # 15) onRemoteMethodCall — полный data (один пакет + initSpaceData-хвост)
            resp_data = (
                b"\xfa\x01\n\x00n\x08\x00\x00\n\x01x\x03\x00\x00"
                b"A\x00\x1f\x00\x01\x00\x00\x00_mapping\x00spaces/xinshoucun\x00"
            )
            while resp_data:
                resp_msg, data_tail = serializer.deserialize(memoryview(resp_data))
                assert resp_msg is not None
                _ = await back_channel.send_msg(resp_msg)
                resp_data = data_tail.tobytes()

            # 16) initSpaceData — data целиком
            resp_data = (
                b"A\x00\x1f\x00\x01\x00\x00\x00_mapping\x00spaces/xinshoucun\x00"
            )
            resp_msg = serializer.deserialize(memoryview(resp_data))[0]
            assert resp_msg is not None
            _ = await back_channel.send_msg(resp_msg)

            # 17) onSetEntityPosAndDir — полный data (склеенный: position + onEntityEnterSpace)
            resp_data = (
                b"\x0c\x00\x1c\x00n\x08\x00\x00\x81\xe5@D\x83\x00SC3#BD"
                b"\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00"
                b"\xfd\x01\t\x00n\x08\x00\x00\x01\x00\x00\x00\x00"
            )
            while resp_data:
                resp_msg, data_tail = serializer.deserialize(memoryview(resp_data))
                assert resp_msg is not None
                _ = await back_channel.send_msg(resp_msg)
                resp_data = data_tail.tobytes()

            # 18) onEntityEnterSpace — data целиком
            resp_data = b"\xfd\x01\t\x00n\x08\x00\x00\x01\x00\x00\x00\x00"
            resp_msg = serializer.deserialize(memoryview(resp_data))[0]
            assert resp_msg is not None
            _ = await back_channel.send_msg(resp_msg)

            return

    @override
    def __str__(self) -> str:
        return f"{self.__class__.__name__}()"

    __repr__ = __str__  # pyright: ignore[reportUnannotatedClassAttribute]
