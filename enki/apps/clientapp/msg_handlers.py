from __future__ import annotations

import logging
from typing import TYPE_CHECKING, override

from enki.apps.clientapp.entity_sub_system.ehelper import EntityHelper
from enki.apps.clientapp.entity_sub_system.entity_msg_parsers import (
    OnEntityEnterWorldParser,
    OnUpdatePropertysEntityMsgParser,
)
from enki.misc import devonly
from enki.msg_parser.client_msg_parser import (
    OnCreatedProxiesMsgParser,
)

if TYPE_CHECKING:
    from enki.apps.clientapp.clientapp import ClientApp
    from enki.apps.clientapp.entity_sub_system.ehelper import EntityHelper
    from enki.msg.message import Message


logger = logging.getLogger(__name__)


class Handler:

    def handle(self, msg: Message) -> None:
        """Handle a message."""

    def __str__(self) -> str:
        return f"{self.__class__.__name__}()"

    __repr__ = __str__


class _ClientAppHandler(Handler):

    def __init__(self, entity_helper: EntityHelper, app: ClientApp) -> None:
        super().__init__()

        self._app: ClientApp = app
        self._entity_helper: EntityHelper = entity_helper


class OnUpdatePropertysClientAppHandler(_ClientAppHandler):

    @override
    def handle(self, msg: Message) -> None:
        logger.debug("[%s] %s", self, devonly.func_args_values())

        res = OnUpdatePropertysEntityMsgParser(self._entity_helper).parse(msg)
        assert res.result is not None

        pd = res.result
        entity_id = pd.entity_id

        for prop_name, ec_property_data in pd.ec_properties.items():
            for properties in ec_property_data.values():
                self._app.game.update_component_properties(
                    entity_id, prop_name, properties
                )

        self._app.game.update_entity_properties(entity_id, pd.e_properties)


class OnUpdatePropertysOptimizedClientAppHandler(_ClientAppHandler):

    _SAVE_MSG_TEMPL = (
        'There is NO entity "{entity_id}". Save the message to handle it in the future.'
    )

    def handle(self, msg: Message) -> OnUpdatePropertysHandlerResult:
        logger.debug(f"[{self}] ({devonly.func_args_values()})")
        OnUpdatePropertysOptimizedHandler(self._entity_helper)
        data: memoryview = msg.get_values()[0]
        entity_id, data = handler.get_entity_id(data)

        if not self._entity_helper.get_entity_cls_name_by_eid(entity_id):
            self._app.add_pending_msg(entity_id, msg)
            return OnUpdatePropertysHandlerResult(
                success=False,
                result=OnUpdatePropertysParsedData(NoValue.NO_ENTITY_ID, {}),
                text=self._SAVE_MSG_TEMPL.format(entity_id=entity_id),
            )

        return handler.handle(msg)


class OnCreatedProxiesClientAppHandler(_ClientAppHandler):

    def handle(self, msg: Message) -> None:
        logger.debug("[%s] %s", self, devonly.func_args_values())

        res = OnCreatedProxiesMsgParser().parse(msg)
        assert res.success
        assert res.result is not None

        pd = res.result

        self._entity_helper.on_entity_created(
            pd.entity_id, pd.entity_type, is_player=True
        )

        desc = self._entity_helper.get_entity_descr_by_cls_name(pd.entity_type)
        self._app.game.call_entity_created(
            pd.entity_id, entity_cls_name=pd.entity_type, session_key=pd.rnd_uuid
        )
        for comp_name in desc.component_names:
            self._app.game.call_component_onAttached(pd.entity_id, comp_name)

        # self._app.resend_pending_msgs(res.result.entity_id)


class OnEntityEnterWorldClientAppHandler(_ClientAppHandler):

    def handle(self, msg: Message) -> None:
        logger.debug("[%s] %s", self, devonly.func_args_values())
        res = OnEntityEnterWorldParser(self._entity_helper).parse(msg)
        assert res.success
        assert res.result is not None

        pd = res.result
        entity_id = pd.entity_id

        desc = self._entity_helper.get_entity_descr_by_uid(pd.entity_type_id)
        if not self._entity_helper.is_player(entity_id):
            # The proxy entity (aka player) is initialized in the onCreatedProxies.
            # The other entities are initialized here.
            self._app.game.call_entity_created(entity_id, desc.name, is_player=False)
            for comp_name in desc.component_names:
                self._app.game.call_component_onAttached(entity_id, comp_name)

            self._entity_helper.on_entity_created(
                pd.entity_id, desc.name, is_player=False
            )

        self._app.game.call_entity_method(entity_id, "onEnterWorld")

        for comp_name in desc.component_names:
            self._app.game.call_component_method(entity_id, comp_name, "onEnterWorld")

        self._app.game.update_entity_properties(
            entity_id, {"onGround": pd.is_on_ground}
        )


# [2026-02-21 19:03 burov_alexey@mail.ru]:
# Это в клиент Baseapp нужно.
# @dataclass
# class OnKickedHandlerParsedData(ParsedMsgData):
#     ret_code: ServerError


# @dataclass
# class OnKickedHandlerResult(HandlerResult):
#     success: bool
#     result: OnKickedHandlerParsedData
#     msg_id: int = msgspec.app.client.onKicked.id
#     text: str = ""


# class OnKickedHandler(Handler):

#     def __init__(self, app: ClientApp) -> None:
#         super().__init__()
#         self._app = app

#     def handle(self, msg: Message) -> OnKickedHandlerResult:
#         code: int = msg.get_values()[0]
#         server_error = ServerError(code)
#         return OnKickedHandlerResult(
#             True, OnKickedHandlerParsedData(server_error)
#         )
