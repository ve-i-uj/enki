"""Enums of KBEngine."""

from __future__ import annotations

from enum import Enum, IntEnum


class DistributionFlag(Enum):
    """Флаги синхронизации данных между компонентами.

    См. "KBEngine overview(en).pptx" стр. 49
    """

    UNKNOWN = 0x00000000
    """Неизвестный/незаданный флаг."""

    CELL_PUBLIC = 0x00000001
    """Данные доступны всем в cell-пространстве."""

    CELL_PRIVATE = 0x00000002
    """Данные доступны только внутри cell-сущности."""

    ALL_CLIENTS = 0x00000004
    """Данные рассылаются всем клиентам."""

    CELL_PUBLIC_AND_OWN = 0x00000008
    """Данные доступны всем в cell-пространстве и владельцу."""

    OWN_CLIENT = 0x00000010
    """Данные доступны только клиенту-владельцу."""

    BASE_AND_CLIENT = 0x00000020
    """Данные доступны base-части и клиенту."""

    BASE = 0x00000040
    """Данные доступны только base-части."""

    OTHER_CLIENTS = 0x00000080
    """Данные доступны другим клиентам (не владельцу)."""

    COMPONENT_1 = 253
    """Служебный флаг компонента 1."""

    COMPONENT_2 = 97
    """Служебный флаг компонента 2."""

    COMPONENT_3 = 157
    """Служебный флаг компонента 3."""

    @property
    def is_base_flag(self) -> bool:
        """Относится ли флаг к base-области.

        :return: True, если флаг входит в ``get_base_flags()``.
        """
        return self in self.get_base_flags()

    @property
    def is_cell_flag(self) -> bool:
        """Относится ли флаг к cell-области.

        :return: True, если флаг входит в ``get_cell_flags()``.
        """
        return self in self.get_cell_flags()

    @property
    def is_client_flag(self) -> bool:
        """Относится ли флаг к клиентской области.

        :return: True, если флаг входит в ``get_client_flags()``.
        """
        return self in self.get_client_flags()

    @classmethod
    def get_set_method_flags(cls) -> list[DistributionFlag]:
        """Флаги, для которых нужно будет сгенерировать set_ методы.

        :return: Список флагов, требующих генерации set-методов.
        """
        return [cls.ALL_CLIENTS, cls.OTHER_CLIENTS, cls.OWN_CLIENT]

    @classmethod
    def get_base_flags(cls) -> list[DistributionFlag]:
        """Флаги, относящиеся к base-области.

        См. "KBEngine overview(en).pptx" стр. 49.

        :return: Список base-флагов.
        """
        return [cls.BASE, cls.BASE_AND_CLIENT]

    @classmethod
    def get_cell_flags(cls) -> list[DistributionFlag]:
        """Флаги, относящиеся к cell-области.

        :return: Список cell-флагов.
        """
        return [
            cls.CELL_PUBLIC,
            cls.CELL_PRIVATE,
            cls.CELL_PUBLIC_AND_OWN,
            cls.ALL_CLIENTS,
            cls.OTHER_CLIENTS,
            cls.OWN_CLIENT,
        ]

    @classmethod
    def get_client_flags(cls) -> list[DistributionFlag]:
        """Флаги, относящиеся к клиентской области.

        :return: Список клиентских флагов.
        """
        return [
            cls.ALL_CLIENTS,
            cls.OTHER_CLIENTS,
            cls.OWN_CLIENT,
            cls.BASE_AND_CLIENT,
        ]


class ServerError(Enum):
    """Server errors are mainly used by the server.

    See kbe/src/lib/server/server_errors.h
    """

    SUCCESS = 0  # Success.
    SRV_NO_READY = 1  # The server is not ready.
    SRV_OVERLOAD = 2  # he server load is too heavy.
    ILLEGAL_LOGIN = 3  # Illegal login.
    NAME_PASSWORD = 4  # The username or password is incorrect.
    NAME = 5  # The username is incorrect.
    PASSWORD = 6  # The password is incorrect.
    ACCOUNT_CREATE_FAILED = 7  # Failed to create account.
    # The operation is too busy (for example, the account was created N times in a row when the previous request of the server was not completed).
    BUSY = 8
    ACCOUNT_LOGIN_ANOTHER = 9  # The current account is logged in another place.
    ACCOUNT_IS_ONLINE = (
        10  # You have already logged in, and the server refuses to log in again.
    )
    PROXY_DESTROYED = (
        11  # The proxy associated with the client has been destroyed on the server.
    )
    ENTITYDEFS_NOT_MATCH = 12  # entityDefs does not match.
    IN_SHUTTINGDOWN = 13  # The server is shutting down
    NAME_MAIL = 14  # The email address is wrong.
    ACCOUNT_LOCK = 15  # The account is frozen.
    ACCOUNT_DEADLINE = 16  # The account has expired.
    ACCOUNT_NOT_ACTIVATED = 17  # The account is not activated.
    VERSION_NOT_MATCH = 18  # Does not match the version of the server.
    OP_FAILED = 19  # The operation failed.
    SRV_STARTING = 20  # The server is starting.
    ACCOUNT_REGISTER_NOT_AVAILABLE = (
        21  # The account registration function is not open.
    )
    CANNOT_USE_MAIL = 22  # Email address cannot be used.
    NOT_FOUND_ACCOUNT = 23  # This account cannot be found.
    DB = 24  # Database error (please check dbmgr log and DB).
    USER1 = 25  # User-defined error code 1
    USER2 = 26  # User-defined error code 2
    USER3 = 27  # User-defined error code 3
    USER4 = 28  # User-defined error code 4
    USER5 = 29  # User-defined error code 5
    USER6 = 30  # User-defined error code 6
    USER7 = 31  # User-defined error code 7
    USER8 = 32  # User-defined error code 8
    USER9 = 33  # User-defined error code 9
    USER10 = 34  # User-defined error code 10
    LOCAL_PROCESSING = 35  # Local processing, usually because something is not processed by a third party but by the KBE server
    ACCOUNT_RESET_PASSWORD_NOT_AVAILABLE = (
        36  # The account reset password function is not open.
    )
    ACCOUNT_LOGIN_ANOTHER_SERVER = (
        37  # The current account is logged in on another server
    )
    MAX = 38  # Please put this one at the end of all errors. This is not an error indicator in itself, but only indicates how many error definitions there are in total


class ClientType(Enum):
    """Type of client.

    See COMPONENT_CLIENT_TYPE (kbe/src/lib/common/common.h)
    """

    UNKNOWN = 0
    """Неизвестный тип клиента."""

    MOBILE = 1  # Mobile, Phone, Pad
    """Мобильный клиент (телефон, планшет)."""

    WIN = 2  # Windows
    """Клиент под Windows."""

    LINUX = 3  # Linux    MAC = 4         # Mac
    """Клиент под Linux."""

    BROWSER = 5  # Web, HTML5, Flash
    """Браузерный клиент (Web, HTML5, Flash)."""

    BOTS = 6  # bots
    """Клиент-бот."""

    MINI = 7  # ???
    """Мини-клиент (назначение не уточнено)."""

    END = 8
    """Маркер конца перечисления."""


class PropertyUType(Enum):
    """Type of dimension data.

    See ENTITY_BASE_PROPERTY_ALIASID (kbe/src/lib/entitydef/common.h)
    """

    # TODO: [25.04.2021 13:56 burov_alexey@mail.ru]
    # Перевести.
    # Из-за того, что у меня все свойства UINT16 (т.е. оптимизация отключена
    # через <aliasEntityID> false </aliasEntityID>), у этих свойств id беруться
    # из messages_fixed_defaults.xml
    #
    POSITION_XYZ = 40000
    """Позиция сущности (x, y, z)."""

    DIRECTION_ROLL_PITCH_YAW = 40001
    """Направление сущности (roll, pitch, yaw)."""

    SPACE_ID = 40002
    """Идентификатор пространства (space id)."""


class ComponentType(IntEnum):
    """Id компонентов в рамках сервера KBEngine."""

    UNKNOWN_COMPONENT = 0
    """Неизвестный компонент."""

    DBMGR = 1
    """Менеджер базы данных."""

    LOGINAPP = 2
    """Компонент аутентификации/логина."""

    BASEAPPMGR = 3
    """Менеджер baseapp-компонентов."""

    CELLAPPMGR = 4
    """Менеджер cellapp-компонентов."""

    CELLAPP = 5
    """Компонент cellapp."""

    BASEAPP = 6
    """Компонент baseapp."""

    CLIENT = 7
    """Клиентский компонент."""

    MACHINE = 8
    """Компонент машины (machine)."""

    CONSOLE = 9
    """Консольный компонент."""

    LOGGER = 10
    """Компонент логирования."""

    BOTS = 11
    """Компонент ботов."""

    WATCHER = 12
    """Компонент наблюдателя (watcher)."""

    INTERFACES = 13
    """Компонент интерфейсов."""

    TOOL = 14
    """Инструментальный компонент."""

    COMPONENT_END = 15
    """Маркер конца перечисления компонентов."""

    SUPERVISOR = 16  # Такого компонента в архитектуре KBEngine нет
    """Служебный компонент-супервизор (в архитектуре KBEngine отсутствует)."""

    def is_multiple_type(self) -> bool:
        """Типов этого компонента может быть запущено несколько.

        :return: True, если компонентов данного типа может быть несколько.

        """
        # if self in [self.CELLAPP, self.BASEAPP, self.LOGINAPP]:
        # Пока тогда буду считать, что Loginapp один. Т.к. его адрес указывается
        # во внешний мир и пока не очень понятно, как их может быть несколько.
        return self in [self.CELLAPP, self.BASEAPP]

    @property
    def is_unknow(self) -> bool:
        """Является ли значение неизвестным компонентом.

        :return: True, если значение вне диапазона известных компонентов.
        """
        return self < 1 or self > 16

    @classmethod
    def is_valid_name(cls, component_name: str) -> bool:
        """Проверяет, является ли переданное имя допустимым именем компонента.

        Args:
            component_name: Имя компонента для проверки (например, "CELLAPP", "BASEAPP")

        Returns:
            True если имя существует в перечислении, False в противном случае

        Examples:
            >>> ComponentType.is_valid_name("CELLAPP")
            True
            >>> ComponentType.is_valid_name("CELLAPP2")
            False
            >>> ComponentType.is_valid_name("unknown")
            False

        """
        return component_name.upper() in cls.__members__

    @classmethod
    def from_name(cls, component_name: str) -> ComponentType:
        """Получает элемент перечисления по имени.

        Args:
            component_name: Имя компонента

        Returns:
            Элемент перечисления ComponentType

        """
        return cls[component_name.upper()]


class ShutdownState(IntEnum):
    """Состояние завершения работы компонента.

    Соответствует enum SHUTDOWN_STATE в KBEngine.
    """

    # enum SHUTDOWN_STATE
    # {
    # 	SHUTDOWN_STATE_STOP = COMPONENT_STATE_RUN,
    # 	SHUTDOWN_STATE_BEGIN = COMPONENT_STATE_SHUTTINGDOWN_BEGIN,
    # 	SHUTDOWN_STATE_RUNNING = COMPONENT_STATE_SHUTTINGDOWN_RUNNING,
    # 	SHUTDOWN_STATE_END = COMPONENT_STATE_STOP
    # };
    STOP = 1
    """Остановка (соответствует ComponentState.RUN)."""

    BEGIN = 2
    """Начало завершения работы."""

    RUNNING = 3
    """Процесс завершения работы выполняется."""

    END = 4
    """Завершение работы окончено."""


class ComponentState(IntEnum):
    """Состояние компонента KBEngine."""

    INIT = 0
    """Инициализация."""

    RUN = 1
    """Работа."""

    SHUTTINGDOWN_BEGIN = 2
    """Начало завершения работы."""

    SHUTTINGDOWN_RUNNING = 3
    """Процесс завершения работы выполняется."""

    STOP = 4
    """Остановлен."""


COMPONENT_STATE_BY_SHUTDOWN_STATE = {
    ShutdownState.STOP: ComponentState.RUN,
    ShutdownState.BEGIN: ComponentState.SHUTTINGDOWN_BEGIN,
    ShutdownState.RUNNING: ComponentState.SHUTTINGDOWN_RUNNING,
    ShutdownState.END: ComponentState.STOP,
}
"""Соответствие состояний завершения работы состояниям компонента."""


class DataDownloadType(IntEnum):
    """Тип потока данных в сообщении Client::onStreamDataStarted ."""

    DATA_DOWNLOAD_STREAM_FILE = 1
    """Поток данных из файла."""

    DATA_DOWNLOAD_STREAM_STRING = 2
    """Поток данных из строки."""


class GlobalDataTypeEnum(IntEnum):
    """Тип глобальных данных в KBEngine."""

    GLOBAL = 0
    """Глобальные данные."""

    BASEAPP = 1
    """Данные baseapp."""

    CELLAPP = 2
    """Данные cellapp."""


class AccountType(IntEnum):
    """Тип аккаунта.

    См. enum ACCOUNT_TYPE
    kbe/src/lib/common/common.h
    """

    NORMAL = 1
    """Обычный аккаунт."""

    MAIL = 2
    """Аккаунт, привязанный к email."""

    SMART = 3
    """Smart-аккаунт."""
