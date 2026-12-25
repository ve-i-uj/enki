"""Parser for converting network chunks to deserialized message data."""

from __future__ import annotations

import copy
import logging
from asyncio import CancelledError, Event
from collections import deque
from ipaddress import IPv4Address
from typing import TYPE_CHECKING, ClassVar, Self

from enki import msgspec
from enki.kbeenum import ComponentType
from enki.kbetype.decoders.custom_decoders import MESSAGE_ID
from enki.misc import devonly
from tools.msgreader.readers.deserializers import (
    DeserializeMsgResult,
    DeserializeMsgResultData,
    deserialize_msg,
    deserialize_msg_id,
    deserialize_msg_without_id_and_len,
)

from .msg_data import MsgData

if TYPE_CHECKING:
    from enki.msg.msg_descr import MsgId
    from tools.msgreader.readers.pcap_msg_reader.msg_data.ip2component import (
        Ip2ComponentType,
    )
    from tools.msgreader.readers.pcap_msg_reader.net_chunk.net_chunk_consumer import (
        PcapFileNetChunkData,
    )

logger = logging.getLogger(__name__)


class NetChunk2MsgDataParser:
    """Service that produces deserialized KBEngine messages from packet data.

    This parser processes network chunks from pcap files and converts them
    into structured message data with component type information.
    """

    # Сообщения, которых может быть несколько в одном сетевом пакете
    _MULTY_MSG_IDS_IN_PACKET: ClassVar[set[MsgId]] = {
        msgspec.cellappmgr.updateCellapp.id,
        msgspec.client.onRemoteMethodCall.id,
        msgspec.client.onUpdatePropertys.id,
        msgspec.client.onSetEntityPosAndDir.id,
        msgspec.client.onUpdateBasePos.id,
        msgspec.client.onUpdateData_xz_ypr_optimized.id,
        msgspec.client.onUpdateData_xyz_optimized.id,
        msgspec.baseapp.onEntityCall.id,
        msgspec.baseapp.forwardMessageToClientFromCellapp.id,
    }

    def __init__(self, ip2component_type: Ip2ComponentType) -> None:
        """Initialize the parser.

        Args:
            ip2component_type: Mapping from IP addresses to component types.

        """
        self._ip2component_type = ip2component_type
        self._msgs_data: deque[MsgData] = deque()
        self._stoped = False
        self._stoped_event = Event()

        self._forwardMessageToClientFromCellapp_msgs: list[str] = []

    def parse(self, pcap_file_net_chunk_data: PcapFileNetChunkData) -> None:
        """Parse a network chunk and store the resulting message data.

        Args:
            pcap_file_net_chunk_data: Container with network chunk data
                and associated file metadata.

        """
        logger.debug("[%s] %s", self, devonly.func_args_values())

        net_chunk_data = pcap_file_net_chunk_data.net_chunk_data
        host_ip_addr = pcap_file_net_chunk_data.pcap_file_stem.host_ip_addr
        str_data = pcap_file_net_chunk_data.net_chunk_data.data
        component_id = pcap_file_net_chunk_data.pcap_file_stem.component_id

        # Если они с хоста, но не на публичные порты, то это мусор. Или на хост,
        # но не с публичного порта - тоже мусор (телеметрия, например).
        if (
            (
                str(net_chunk_data.dst).endswith(".1")
                and net_chunk_data.is_tcp
                and (net_chunk_data.tcp_src_port not in (20013, 20015))
            )
            or (
                str(net_chunk_data.src).endswith(".1")
                and net_chunk_data.is_tcp
                and (net_chunk_data.tcp_dst_port not in (20013, 20015))
            )
            or (
                str(net_chunk_data.dst).endswith(".1")
                and net_chunk_data.is_udp
                and (net_chunk_data.udp_src_port not in (20086, 20005))
            )
            or (
                str(net_chunk_data.src).endswith(".1")
                and net_chunk_data.is_udp
                and (net_chunk_data.udp_dst_port not in (20086, 20005))
            )
        ):
            logger.debug(
                "[%s] The source or destination ip is the host IP. Skip parsing",
                self,
            )
            return

        host_comp_type = self._ip2component_type.get_component_type_by_ip_addr(
            host_ip_addr
        )
        if host_comp_type.is_unknow:
            logger.warning(
                "[%s] The component type of the host ip '%s' is unknown. Check "
                "the mapping config. Skip parsing",
                self,
                host_ip_addr,
            )
            return

        src_comp_type = self._ip2component_type.get_component_type_by_ip_addr(
            net_chunk_data.src
        )
        dst_comp_type = self._ip2component_type.get_component_type_by_ip_addr(
            net_chunk_data.dst
        )
        if (
            dst_comp_type == ComponentType.UNKNOWN_COMPONENT
            and net_chunk_data.dst == IPv4Address("255.255.255.255")
        ):
            dst_comp_type = ComponentType.SUPERVISOR

        comp_type_in_filename = pcap_file_net_chunk_data.pcap_file_stem.component_type

        # Sanity check to prevent confusion between file variables.
        # Ensure the component name in the filename matches its IP mapping.
        if comp_type_in_filename != host_comp_type:
            logger.warning(
                "[%s] The component type in the mapping file ('%s') and the "
                "component type by ip from file ('%s') are not equal. Check "
                "the mapping config. Skip parsing",
                self,
                comp_type_in_filename,
                host_comp_type,
            )
            return

        # Подбор компонента для выбора сериализатора сообощений
        comp_type = ComponentType.UNKNOWN_COMPONENT
        if host_ip_addr == net_chunk_data.dst:
            # Incoming message to the component. The message serializer
            # is needed for the component where the pcap file was captured.
            comp_type = comp_type_in_filename
        elif net_chunk_data.dst == IPv4Address("255.255.255.255"):
            # This could be a broadcast message within the container.
            # Broadcast messages are sent to Machine/Supervisor during service startup.
            # Switch serializer to Machine component.
            comp_type = ComponentType.SUPERVISOR
        else:
            # This can only be an outgoing message to another component.
            # Find which component it is by its IP address.
            comp_type = self._ip2component_type.get_component_type_by_ip_addr(
                net_chunk_data.dst
            )

        result = deserialize_msg(str_data, comp_type)

        if (
            not result.success
            and dst_comp_type == ComponentType.BASEAPP
            and src_comp_type == ComponentType.CELLAPP
        ):
            msg_id_res = deserialize_msg_id(str_data)
            if (
                msg_id_res.result.msg_id is not None
                and msg_id_res.result.msg_id
                == msgspec.baseapp.forwardMessageToClientFromCellapp.id
            ):
                # Это может быть кусок Baseapp::forwardMessageToClientFromCellapp.
                # А всё сообщение не влезлов в сегмент.
                self._forwardMessageToClientFromCellapp_msgs.append(str_data)
                return

            if (
                msg_id_res.result.msg_id is not None
                and msg_id_res.result.msg_id == 0
                and len(self._forwardMessageToClientFromCellapp_msgs) == 1
            ):
                chunk_1 = self._forwardMessageToClientFromCellapp_msgs.pop()
                str_data = chunk_1 + str_data
                result = deserialize_msg(str_data, comp_type)

        if (
            result.success
            and result.result.msg is not None
            and comp_type == ComponentType.INTERFACES
            and result.result.msg.id == msgspec.interfaces.reqCloseServer.id
            and len(result.result.data_tail) != 0
        ):
            # Это не reqCloseServer, а скорей всего Interfaces::onLookApp
            result = deserialize_msg_without_id_and_len(
                str_data, msgspec.interfaces.onLookApp.name
            )

        # Есть сообщения, которых может придти несколько в одном пакете. Пока
        # пропишу их руками. Т.к. нужно ловить неудачный парсинг, который
        # расчитан на то, что всего одно сообщение в пакете.
        if (
            result.success
            and result.result.data_tail
            and result.result.msg is not None
            and result.result.msg.id in self._MULTY_MSG_IDS_IN_PACKET
        ):
            # Нужно создать новый результат, у которого нет хвоста
            new_result = DeserializeMsgResult(
                success=True,
                result=DeserializeMsgResultData(result.result.msg, data_tail=b""),
            )
            msg_data = MsgData(
                host_comp_type,
                src_comp_type,
                dst_comp_type,
                new_result,
                net_chunk_data,
                component_id,
            )
            self._msgs_data.append(msg_data)
            self._stoped_event.set()

            # А оставшиеся данные с другим сообщением снова отправим на парсинг
            tail_pcap_file_net_chunk_data = copy.deepcopy(pcap_file_net_chunk_data)
            tail_pcap_file_net_chunk_data.net_chunk_data.data = (
                result.result.data_tail.hex()
            )
            self.parse(tail_pcap_file_net_chunk_data)
            return

        # DBMgr:: <неизвестное сообщение длиной 11 байт>
        if (
            src_comp_type == ComponentType.DBMGR
            and dst_comp_type == ComponentType.DBMGR
            and len(result.result.data_tail) == 11
        ):
            logger.debug("[%s] Unknow Dbmgr self message", self)
            return

        # Logger:: <неизвестное сообщение длиной 4 байта>
        if (
            src_comp_type == ComponentType.DBMGR
            and dst_comp_type == ComponentType.LOGGER
            and len(result.result.data_tail) == 4
        ):
            logger.debug("[%s] Unknow Dbmgr --> Logger message (%s)", self, str_data)
            return

        # This might be a message without envelope containing msgId.
        # Try to read it "bare". There aren't many such messages.
        if (
            (not result.success or result.result.data_tail)
            and net_chunk_data.is_tcp
            and comp_type != ComponentType.CLIENT
        ):
            # Возможно, это ::onLookApp (ответ на lookApp)
            msg_descr = msgspec.get_msg_descr_by_name(comp_type, "onLookApp")
            assert msg_descr is not None
            result = deserialize_msg_without_id_and_len(str_data, msg_descr.name)
            if result.success and not result.result.data_tail:
                logger.debug(
                    "[%s] The message without envelope has been parsed",
                    self,
                )
            else:
                # Искуственно создаём объект у которого не получилось распарсить,
                # т.к. или не получилось или есть хвост.
                result = DeserializeMsgResult(
                    False,
                    DeserializeMsgResultData(None, result.result.data_tail),
                )

        if (not result.success or result.result.data_tail) and net_chunk_data.is_udp:
            msgs = (
                msgspec.machine.queryComponentID,
                msgspec.machine.onBroadcastInterface,
            )
            for msg in msgs:
                result = deserialize_msg_without_id_and_len(str_data, msg.name)
                if (
                    result.success
                    and msg == msgspec.machine.queryComponentID
                    and result.result.msg is not None
                    and int(result.result.msg.get_values()[0])  # type: ignore
                    > ComponentType.SUPERVISOR.value
                ):
                    # Это не Machine::queryComponentID, т.к. первое значение
                    # не тип компонента (выходит за границы)
                    continue
                if result.success and not result.result.data_tail:
                    logger.debug(
                        "[%s] The message without envelope has been parsed",
                        self,
                    )
                    break

        # Client::onImportClientMessages без оболочки приходит
        if comp_type == ComponentType.CLIENT and not result.success:
            result = deserialize_msg_without_id_and_len(
                str_data, msgspec.client.onImportClientMessages.name
            )

        # Если не получилось и назначение Logger, то это может быть
        # Logger::writeLog в нескольких пакетах. Иначе он распарсится уже должен
        # был.
        if (
            not result.success
            and dst_comp_type == ComponentType.LOGGER
            and src_comp_type != ComponentType.LOGGER
            and net_chunk_data.is_tcp
        ):
            logger.debug(
                "[%s] The data cannot be decoded. Logger::writeLog? (data = '%s')",
                self,
                result.result.data_tail,
            )
            return

        if not result.success or result.result.data_tail:
            logger.warning(
                "[%s] The message cannot be parsed. Logic error! "
                "(comp_type = %s, pcap_file_net_chunk_data = %s)",
                self,
                comp_type.name,
                pcap_file_net_chunk_data,
            )

        msg_data = MsgData(
            host_comp_type,
            src_comp_type,
            dst_comp_type,
            result,
            net_chunk_data,
            component_id,
        )
        self._msgs_data.append(msg_data)

        self._stoped_event.set()

    def stop(self) -> None:
        """Signal the iterator to stop.

        This method should be called when no more data will be added
        to the parser, allowing the async iterator to complete.
        """
        self._stoped = True
        self._stoped_event.set()

    def __aiter__(self) -> Self:
        """Return the async iterator instance.

        Returns:
            The parser instance itself, which is also an async iterator.

        """
        return self

    async def __anext__(self) -> MsgData:
        """Get the next parsed message asynchronously.

        Returns:
            The next MsgData object from the parsed messages queue.

        Raises:
            StopAsyncIteration: When there are no more messages and
                stop() has been called.

        """
        if self._msgs_data:
            return self._msgs_data.popleft()

        if self._stoped:
            raise StopAsyncIteration

        self._stoped_event.clear()

        try:
            await self._stoped_event.wait()
        except CancelledError as err:
            raise StopAsyncIteration from err

        return await self.__anext__()

    def __str__(self) -> str:
        """String representation of the parser instance."""
        return f"{self.__class__.__name__}()"
