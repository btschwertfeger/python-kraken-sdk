# -*- mode: python; coding: utf-8 -*-
#
# Copyright (C) 2023 Benjamin Thomas Schwertfeger
# https://github.com/btschwertfeger
#
# SPDX-License-Identifier: Apache-2.0
#

"""Module implementing utility functions used across the package"""

from __future__ import annotations

from contextvars import ContextVar
from enum import Enum, auto

# The websocket client whose connection task runs the current code
CONNECTION_OF: ContextVar[object | None] = ContextVar("connection_of", default=None)


class WSState(Enum):
    """Enum class representing the state of the WebSocket connection"""

    INIT = auto()  # Initial state
    CONNECTING = auto()  # Connection is being established
    CONNECTED = auto()  # Connection is established
    RECONNECTING = auto()  # Connection is being re-established
    CANCELLING = auto()  # Connection is being cancelled
    ERRORHANDLING = auto()  # Error is being handled
    ERROR = auto()  # Error occurred
    CLOSED = auto()  # Connection is closed
