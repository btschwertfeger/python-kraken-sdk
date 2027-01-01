# -*- mode: python; coding: utf-8 -*-
#
# Copyright (C) 2026 Benjamin Thomas Schwertfeger
# https://github.com/btschwertfeger
#
# SPDX-License-Identifier: Apache-2.0
#

"""Fixtures shared across the Spot and Futures tests"""

from __future__ import annotations

from asyncio import all_tasks, current_task, wait_for
from contextlib import suppress
from socket import create_server
from time import monotonic
from typing import TYPE_CHECKING, Self

import pytest

if TYPE_CHECKING:
    from collections.abc import Coroutine, Iterator
    from socket import socket
    from typing import Any


class SilentServer:
    """A TCP listener that never answers, so no connection can be established."""

    def __init__(self: Self, listener: socket) -> None:
        self.__listener: socket = listener
        self.address: str = "{}:{}".format(*listener.getsockname())

    async def expect_timeout(self: Self, start: Coroutine[Any, Any, Any]) -> int:
        """
        Checks that ``start`` gives up in time without leaving tasks behind and
        returns the number of connections it opened.
        """
        started = monotonic()
        with pytest.raises(TimeoutError, match="Could not connect to the Kraken API!"):
            await wait_for(start, 11.5)
        assert monotonic() - started >= 9.5
        assert all_tasks() == {current_task()}

        connections = 0
        with suppress(BlockingIOError):
            while True:
                self.__listener.accept()[0].close()
                connections += 1
        return connections


@pytest.fixture
def silent_server() -> Iterator[SilentServer]:
    """Provides a server that makes connecting impossible."""
    with create_server(("127.0.0.1", 0)) as listener:
        listener.settimeout(0)
        yield SilentServer(listener)
