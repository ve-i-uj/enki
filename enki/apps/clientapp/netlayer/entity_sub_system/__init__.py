"""Подсистема сущностей.

Хранит данные о созданных, удалённых сущностях. Знает данные конфигурационного
файла kbengine.xml. Сериализут и десериализует сообщения сущностей (их RPC) в
KBEngine сообщения и обратно.

Сериализация / десериализация RPC делается на основе сгенерированных
сериализаторов по entity_defs и types.xml + данные из конфига kbengine.xml и
кол-ва сущностей.

Подсистема сущностей относится к сетевому слою (сеть, байты, декодеры,
сериализаторы, сообщения). Её ответственность сериализовать / десериализовать
каждый вызов RPC-сущности.
"""

from .ehelper import EntityHelper
from .entity_msg_parsers import (
    EntityId,
    OnCreatedProxiesEntityMsgParser,
    OnEntityEnterWorldEntityMsgParser,
    OnRemoteMethodCallEntityMsgParser,
    OnUpdatePropertysEntityMsgParser,
)
from .ientity_rpc_serializer import (
    EntityBaseRPCSerializer,
    EntityCellRPCSerializer,
    EntityComponentBaseRPCSerializer,
    EntityComponentCellRPCSerializer,
    EntityComponentName,
    EntityTypeId,
    IEntityComponentRPCSerializer,
    IEntityRPCSerializer,
    IRPCSerializer,
)

__all__ = [
    "EntityBaseRPCSerializer",
    "EntityCellRPCSerializer",
    "EntityComponentBaseRPCSerializer",
    "EntityComponentCellRPCSerializer",
    "EntityComponentName",
    "EntityHelper",
    "EntityId",
    "EntityTypeId",
    "IEntityComponentRPCSerializer",
    "IEntityRPCSerializer",
    "IRPCSerializer",
    "OnCreatedProxiesEntityMsgParser",
    "OnEntityEnterWorldEntityMsgParser",
    "OnRemoteMethodCallEntityMsgParser",
    "OnUpdatePropertysEntityMsgParser",
]
