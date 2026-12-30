# -*- mode: python; coding: utf-8 -*-
#
# Copyright (C) 2023 Benjamin Thomas Schwertfeger
# All rights reserved.
# https://github.com/btschwertfeger
#
# SPDX-License-Identifier: Apache-2.0
#

"""Checks the internals."""

from __future__ import annotations

from asyncio import run as asyncio_run
from asyncio import sleep as async_sleep
from json import loads
from typing import Self
from unittest import mock

import pytest

from kraken.exceptions import KrakenAuthenticationError
from kraken.spot import SpotWSClient
from kraken.spot.websocket import SpotWSClientBase


@pytest.mark.unit
@pytest.mark.spot
@pytest.mark.spot_websocket
class TestSpotWebSocketInternals:
    """Test class for Spot WebSocket internals."""

    def test_ws_base_client_context_manager(self: Self) -> None:
        """
        Checks that the KrakenSpotWSClientBase can be instantiated as context
        manager.
        """

        async def check_it() -> None:
            class TestClient(SpotWSClientBase):
                async def on_message(self: TestClient, message: dict) -> None:
                    if message == {"error": "yes"}:
                        raise ValueError("Test Error")

            with TestClient(no_public=True) as client:
                with pytest.raises(ValueError, match=r"Test Error"):
                    await client.on_message(message={"error": "yes"})
                await async_sleep(5)

        asyncio_run(check_it())

    def test_ws_base_client_on_message_no_callback(
        self: Self,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        """
        Checks that the KrakenSpotWSClientBase logs a message when no callback
        was defined.
        """

        async def run() -> None:
            client = SpotWSClientBase(no_public=True)
            await client.on_message({"event": "testing"})

        asyncio_run(run())
        assert "Received message but no callback is defined!" in caplog.text

    @pytest.mark.parametrize("method", ["add_group", "cancel_group"])
    def test_group_methods_use_private_connection(self: Self, method: str) -> None:
        """
        Checks that the group order methods are sent over the authenticated
        connection together with the websocket token.
        """

        async def run() -> None:
            client = SpotWSClient(key="key", secret="secret", no_public=True)
            socket = mock.AsyncMock()
            client._priv_conn.socket = socket
            client._priv_conn.ws_conn_details = {"token": "token"}

            await client.send_message(message={"method": method, "params": {}})

            assert loads(socket.send.call_args.args[0]) == {
                "method": method,
                "params": {"token": "token"},
            }
            await client.close()

        asyncio_run(run())

    @pytest.mark.parametrize("method", ["add_group", "cancel_group"])
    def test_group_methods_require_authentication(self: Self, method: str) -> None:
        """Checks that the group order methods need an authenticated client."""

        async def run() -> None:
            client = SpotWSClient()
            with pytest.raises(KrakenAuthenticationError):
                await client.send_message(message={"method": method, "params": {}})
            await client.close()

        asyncio_run(run())
