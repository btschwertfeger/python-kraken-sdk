# -*- mode: python; coding: utf-8 -*-
#
# Copyright (C) 2023 Benjamin Thomas Schwertfeger
# All rights reserved.
# https://github.com/btschwertfeger
#
# SPDX-License-Identifier: Apache-2.0
#

"""
Module that implements helpers for the Kraken Spot Websocket API v2
client tests.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
from pathlib import Path
from typing import TYPE_CHECKING

from kraken.spot import SpotOrderBookClient, SpotWSClient

if TYPE_CHECKING:
    from collections.abc import Callable

FIXTURE_DIR: Path = Path(__file__).resolve().parent / "fixture"
CACHE_DIR: Path = Path(__file__).resolve().parent.parent.parent / ".cache" / "tests"
CACHE_DIR.mkdir(parents=True, exist_ok=True)


def is_not_error(
    value: object | dict | set | tuple | list | str | float | None,
) -> bool:
    """Returns True if 'error' as key not in dict."""
    return isinstance(value, dict) and "error" not in value


class SpotWebsocketClientTestWrapper(SpotWSClient):
    """
    Class that creates an instance to test the SpotWSClient.

    It writes the messages to the log and a file. The log is used
    within the tests, the log file is for local debugging.
    """

    LOG: logging.Logger = logging.getLogger(__name__)

    def __init__(
        self: SpotWebsocketClientTestWrapper,
        key: str = "",
        secret: str = "",
        **kwargs: dict | str | float | bool | None,
    ) -> None:
        super().__init__(key=key, secret=secret, callback=self.on_message, **kwargs)
        self.LOG.setLevel(logging.INFO)
        fh = logging.FileHandler(filename=CACHE_DIR / "spot_ws-v2.log", mode="a")
        fh.setLevel(logging.INFO)
        self.LOG.addHandler(fh)

    async def on_message(self: SpotWebsocketClientTestWrapper, message: dict) -> None:
        """
        This is the callback function that must be implemented
        to handle custom websocket messages.
        """
        self.LOG.info(json.dumps(message))  # the log is read within the tests


class SpotWebsocketClientErrorRecorder(SpotWSClient):
    """Client that records what reaches ``on_error``."""

    def __init__(
        self: SpotWebsocketClientErrorRecorder,
        **kwargs: str | bool | Callable | None,
    ) -> None:
        super().__init__(**kwargs)
        self.errors: list[tuple[Exception, dict]] = []
        self.error_reported: asyncio.Event = asyncio.Event()
        self.connection_ids: list[int] = []

    def record_connection(
        self: SpotWebsocketClientErrorRecorder,
        message: dict,
    ) -> None:
        if message.get("channel") == "status":
            self.connection_ids.append(message["data"][0]["connection_id"])

    async def on_error(
        self: SpotWebsocketClientErrorRecorder,
        error: Exception,
        message: dict,
    ) -> None:
        self.errors.append((error, message))
        self.error_reported.set()
        await super().on_error(error, message)


class SpotWebsocketClientRaisingOnce(SpotWebsocketClientErrorRecorder):
    """Client whose ``on_message`` raises on the first ticker message only."""

    def __init__(self: SpotWebsocketClientRaisingOnce) -> None:
        super().__init__()
        self.failure: tuple[Exception, dict] | None = None
        self.delivered_after_error: asyncio.Event = asyncio.Event()

    async def on_message(self: SpotWebsocketClientRaisingOnce, message: dict) -> None:
        self.record_connection(message)
        if message.get("channel") != "ticker":
            return
        if self.failure is None:
            self.failure = (ValueError("Callback failed"), message)
            raise self.failure[0]
        self.delivered_after_error.set()


class SpotOrderBookClientRaisingWhenInvalid(
    SpotWebsocketClientErrorRecorder,
    SpotOrderBookClient,
):
    """
    Client that marks its book invalid once per snapshot and raises from
    ``on_book_update``, first on the update and then on the checksum notice.
    """

    def __init__(self: SpotOrderBookClientRaisingWhenInvalid) -> None:
        super().__init__()
        self.raised: list[Exception] = []
        self.snapshots: int = 0
        self.resubscribed_twice: asyncio.Event = asyncio.Event()

    async def on_message(
        self: SpotOrderBookClientRaisingWhenInvalid,
        message: dict,
    ) -> None:
        self.record_connection(message)
        await super().on_message(message)

    async def on_book_update(
        self: SpotOrderBookClientRaisingWhenInvalid,
        pair: str,
        message: dict,
    ) -> None:
        if message.get("type") == "snapshot":
            self.snapshots += 1
            if self.snapshots == 3:
                self.resubscribed_twice.set()
            return
        if "error" not in message:
            if len(self.raised) == min(self.snapshots, 2):
                return  # two rounds, one raise each
            # As after a checksum mismatch. The next update validates it again.
            self.get(pair=pair)["valid"] = False
            if self.snapshots == 2:
                return  # raise on the checksum notice instead
        self.raised.append(ValueError("Invalid book"))
        raise self.raised[-1]


class SpotOrderBookClientWrapper(SpotOrderBookClient):
    """
    This class is used for testing the Spot SpotOrderBookClient.

    It writes the messages to the log and a file. The log is used
    within the tests, the log file is for local debugging.
    """

    LOG: logging.Logger = logging.getLogger(__name__)

    def __init__(self: SpotOrderBookClientWrapper) -> None:
        super().__init__()
        self.LOG.setLevel(logging.INFO)

    async def on_message(self: SpotOrderBookClientWrapper, message: dict) -> None:
        self.ensure_log(message)
        await super().on_message(message=message)

    async def on_book_update(
        self: SpotOrderBookClientWrapper,
        pair: str,
        message: dict,
    ) -> None:
        """
        This is the callback function that must be implemented
        to handle custom websocket messages.
        """
        self.ensure_log((pair, message))

    @classmethod
    def ensure_log(cls, content: dict | list) -> None:
        """
        Ensures that the messages are logged.
        Into a file for debugging and general to the log
        to read the logs within the tests.
        """
        cls.LOG.info(json.dumps(content))

        log: str = ""
        with contextlib.suppress(FileNotFoundError):
            log = Path(CACHE_DIR / "spot_orderbook-2.log").read_text(encoding="utf-8")

        with Path(CACHE_DIR / "spot_orderbook.log").open(
            mode="a",
            encoding="utf-8",
        ) as logfile:
            logfile.write(f"{log}\n{json.dumps(content)}")
