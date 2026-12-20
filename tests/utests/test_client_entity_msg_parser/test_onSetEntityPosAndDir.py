import pytest

from enki import msgspec
from enki.apps.clientapp.netlayer.entity_sub_system import EntityHelper
from enki.apps.clientapp.netlayer.entity_sub_system.entity_msg_parsers import (
    OnSetEntityPosAndDirEntityMsgParser,
)
from enki.msg.msg_serializer import MessageSerializer
from tests.data.descr import description, eserializer, kbenginexml


class TestOnSetEntityPosAndDir:
    """Test onSetEntityPosAndDir."""

    async def test_ok(self):
        data = b"\x0c\x00\x1c\x00`\x08\x00\x00\x81\xe5@D\x83\x00SC3#BD\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00"
        serializer = MessageSerializer(msgspec.ClientMsgSpecByID)
        msg, data_tail = serializer.deserialize(memoryview(data))
        assert msg is not None, "Invalid initial data"
        assert not data_tail

        entity_helper: EntityHelper = EntityHelper(
            entity_desc_by_uid=description.DESC_BY_UID,
            entity_rpc_serializer=eserializer.SERIAZER_BY_ECLS_NAME,
            kbenginexml=kbenginexml.root(),
        )

        parser = OnSetEntityPosAndDirEntityMsgParser(entity_helper)
        result = parser.parse(msg)
        assert result.success
        assert result.result is not None

        assert result.result.entity_id == 2144
        assert result.result.direction.x == 0
        assert result.result.direction.y == 0
        assert result.result.direction.z == 0
        assert result.result.position.x != 0
        assert result.result.position.y != 0
        assert result.result.position.z != 0
