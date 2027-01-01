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

import asyncio
from json import loads
from typing import TYPE_CHECKING, Self
from unittest import mock

import pytest

from kraken.exceptions import KrakenAuthenticationError
from kraken.spot import SpotWSClient
from kraken.spot.websocket import SpotWSClientBase
from kraken.spot.websocket.connectors import ConnectSpotWebsocket

from .helper import SpotWebsocketClientErrorRecorder
from .test_spot_base_api_unit import TEST_SECRET

if TYPE_CHECKING:
    from pytest_mock import MockerFixture

    from tests.conftest import SilentServer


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
                await asyncio.sleep(5)

        asyncio.run(check_it())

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

        asyncio.run(run())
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

        asyncio.run(run())

    @pytest.mark.parametrize("method", ["add_group", "cancel_group"])
    def test_group_methods_require_authentication(self: Self, method: str) -> None:
        """Checks that the group order methods need an authenticated client."""

        async def run() -> None:
            client = SpotWSClient()
            with pytest.raises(KrakenAuthenticationError):
                await client.send_message(message={"method": method, "params": {}})
            await client.close()

        asyncio.run(run())

    def test_start_gives_up_when_unreachable(
        self: Self,
        silent_server: SilentServer,
        mocker: MockerFixture,
    ) -> None:
        """
        Checks that a failing start raises, stops all connectors and leaves the
        client able to try again.
        """
        # One attempt per start, so the retry only connects if the counter was reset.
        mocker.patch.object(ConnectSpotWebsocket, "MAX_RECONNECT_NUM", 2)

        async def run() -> None:
            client = SpotWSClient(
                key="key",
                secret=TEST_SECRET,
                ws_url=f"ws://{silent_server.address}",
                auth_ws_url=f"ws://{silent_server.address}",
                rest_url=f"http://{silent_server.address}",
            )
            connections = await silent_server.expect_timeout(client.start())
            assert connections > 0
            entered = client.__aenter__()  # noqa: PLC2801
            assert await silent_server.expect_timeout(entered) == connections
            # ``__aexit__`` does not run, so nothing is left for the caller to close.
            with pytest.raises(RuntimeError, match="Session is closed"):
                await client.request("GET", "/0/public/Time", auth=False)

        asyncio.run(run())

    def test_close_during_failing_start(
        self: Self,
        silent_server: SilentServer,
    ) -> None:
        """Checks that closing while ``start`` is still waiting does not fail."""

        async def run() -> None:
            client = SpotWSClient(ws_url=f"ws://{silent_server.address}")
            starting = asyncio.create_task(client.start())
            await asyncio.sleep(3)  # the connect attempt is in flight
            await client.close()
            with pytest.raises(
                TimeoutError,
                match="Could not connect to the Kraken API!",
            ):
                await asyncio.wait_for(starting, 11.5)

        asyncio.run(run())

    def test_cancelled_close_stops_connecting(
        self: Self,
        silent_server: SilentServer,
    ) -> None:
        """Checks that cancelling ``close`` also cancels the connection."""

        async def run() -> None:
            client = SpotWSClient(ws_url=f"ws://{silent_server.address}")
            starting = asyncio.create_task(client.start())
            await asyncio.sleep(3)  # the connect attempt is in flight
            with pytest.raises(TimeoutError):
                await asyncio.wait_for(client.close(), 1)
            assert asyncio.all_tasks() == {asyncio.current_task(), starting}
            starting.cancel()
            await client.close()  # the cancelled one left the session open

        asyncio.run(run())

    @pytest.mark.parametrize(
        "kwargs",
        [{}, {"key": "key", "secret": TEST_SECRET, "no_public": True}],
        ids=["public", "private"],
    )
    def test_callback_error_when_giving_up_reaches_on_error(
        self: Self,
        silent_server: SilentServer,
        mocker: MockerFixture,
        kwargs: dict,
    ) -> None:
        """
        Checks that an error of a callback that fails while the connector reports
        that it gave up reconnecting reaches ``on_error``.
        """
        # The connector gives up right away, without any connection attempt.
        mocker.patch.object(ConnectSpotWebsocket, "MAX_RECONNECT_NUM", 1)

        async def run() -> None:
            error = ValueError("Callback failed")

            async def on_message(message: dict) -> None:  # noqa: ARG001, RUF029
                raise error

            client = SpotWebsocketClientErrorRecorder(
                ws_url=f"ws://{silent_server.address}",
                auth_ws_url=f"ws://{silent_server.address}",
                rest_url=f"http://{silent_server.address}",
                callback=on_message,
                **kwargs,
            )
            starting = asyncio.create_task(client.start())
            await asyncio.wait_for(client.error_reported.wait(), 5)
            starting.cancel()
            await client.close()
            assert client.errors == [
                (
                    error,
                    {
                        "python-kraken-sdk": {
                            "error": "kraken.exceptions.MaxReconnectError",
                        },
                    },
                ),
            ]
            assert client.exception_occur

        asyncio.run(run())

    def test_close_from_connector_task_raises(
        self: Self,
        silent_server: SilentServer,
        mocker: MockerFixture,
    ) -> None:
        """
        Checks that closing from the callback that reports that the connector gave
        up raises instead of waiting for itself.
        """
        mocker.patch.object(ConnectSpotWebsocket, "MAX_RECONNECT_NUM", 1)

        async def run() -> None:
            reported = asyncio.Event()

            async def on_message(message: dict) -> None:  # noqa: ARG001
                with pytest.raises(RuntimeError, match="cannot await on itself"):
                    await client.close()
                reported.set()

            client = SpotWSClient(
                ws_url=f"ws://{silent_server.address}",
                callback=on_message,
            )
            starting = asyncio.create_task(client.start())
            await asyncio.wait_for(reported.wait(), 5)
            starting.cancel()
            await client.close()  # the failed one left the session open

        asyncio.run(run())
