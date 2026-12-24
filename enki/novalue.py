"""Константы под отсутствующие значения."""

# TODO(burov_alexey@mail.ru): [2025-06-25 12:29]
# По разным модулям разнести, где уместна эта логика.

from typing import final


@final
class NoValue:
    NO_ENTITY_CLS_ID = 0
    NO_ENTITY_ID = 0
    NO_ID = 0

    NO_COMPONENT_PROPERTY_ID = 0
    NO_COMPONENT_NAME = ""

    NO_SPACE_ID = 0
