# -*- mode: python; coding: utf-8 -*-
#
# Copyright (C) 2023 Benjamin Thomas Schwertfeger
# All rights reserved.
# https://github.com/btschwertfeger
#
# SPDX-License-Identifier: Apache-2.0
#

"""Module that implements the unit and integration tests for the Futures websocket client"""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pytest_mock import MockerFixture

    from tests.conftest import SilentServer

from asyncio import sleep as async_sleep

import pytest

from kraken.futures import FuturesWSClient
from kraken.futures.websocket import ConnectFuturesWebsocket

from .helper import FuturesWebsocketClientTestWrapper
from .test_futures_base_api_unit import TEST_SECRET


@pytest.mark.integration
@pytest.mark.futures
@pytest.mark.futures_websocket
def test_create_public_client(caplog: pytest.LogCaptureFixture) -> None:
    """
    Checks if the unauthenticated websocket client
    can be instantiated.
    """

    async def instantiate_client() -> None:
        client = FuturesWebsocketClientTestWrapper()
        await client.start()
        await async_sleep(4)
        assert not client.is_auth
        await client.close()
        await async_sleep(2)

    asyncio.run(instantiate_client())

    assert "{'event': 'info', 'version': 1}" in caplog.text


@pytest.mark.integration
@pytest.mark.futures
@pytest.mark.futures_auth
@pytest.mark.futures_websocket
def test_create_private_client(
    futures_api_key: str,
    futures_secret_key: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """
    Checks if the authenticated websocket client
    can be instantiated.
    """

    async def instantiate_client() -> None:
        async with FuturesWebsocketClientTestWrapper(
            key=futures_api_key,
            secret=futures_secret_key,
        ) as client:
            assert client.is_auth
            await async_sleep(4)

    asyncio.run(instantiate_client())

    assert "{'event': 'info', 'version': 1}" in caplog.text


@pytest.mark.unit
@pytest.mark.futures
@pytest.mark.futures_websocket
def test_get_available_public_subscriptions() -> None:
    """
    Checks the ``get_available_public_subscription_feeds`` function.
    """

    expected: list[str] = [
        "trade",
        "book",
        "ticker",
        "ticker_lite",
        "heartbeat",
    ]
    assert all(
        feed in expected
        for feed in FuturesWebsocketClientTestWrapper.get_available_public_subscription_feeds()
    )


@pytest.mark.unit
@pytest.mark.futures
@pytest.mark.futures_websocket
def test_get_available_private_subscriptions() -> None:
    """
    Checks the ``get_available_private_subscription_feeds`` function.
    """

    expected: list[str] = [
        "fills",
        "open_positions",
        "open_orders",
        "open_orders_verbose",
        "balances",
        "deposits_withdrawals",
        "account_balances_and_margins",
        "account_log",
        "notifications_auth",
    ]
    assert all(
        feed in expected
        for feed in FuturesWebsocketClientTestWrapper.get_available_private_subscription_feeds()
    )


@pytest.mark.integration
@pytest.mark.futures
@pytest.mark.futures_websocket
def test_subscribe_public(caplog: pytest.LogCaptureFixture) -> None:
    """
    Checks if the client is able to subscribe to a public feed.
    """

    async def check_subscription() -> None:
        async with FuturesWebsocketClientTestWrapper() as client:
            with pytest.raises(
                TypeError,
                match=r"Parameter products must be type of list\[str\] \(e.g. products=\[\"PF_XBTUSD\"\]\)",
            ):
                await client.subscribe(feed="ticker", products="PF_XBTUSD")  # type: ignore[arg-type]

        async with FuturesWebsocketClientTestWrapper() as client:
            await client.subscribe(feed="ticker", products=["PF_XBTUSD", "PF_SOLUSD"])
            await async_sleep(2)

            subs: list[dict] = client.get_active_subscriptions()
            assert isinstance(subs, list)

            expected_subscriptions: list[dict] = [
                {"event": "subscribe", "feed": "ticker", "product_ids": ["PF_XBTUSD"]},
                {"event": "subscribe", "feed": "ticker", "product_ids": ["PF_SOLUSD"]},
            ]
            assert all(sub in subs for sub in expected_subscriptions)

    asyncio.run(check_subscription())

    for expected in (
        "{'event': 'subscribed', 'feed': 'ticker', 'product_ids': ['PF_XBTUSD']}",
        "{'event': 'subscribed', 'feed': 'ticker', 'product_ids': ['PF_SOLUSD']}",
    ):
        assert expected in caplog.text


@pytest.mark.integration
@pytest.mark.futures
@pytest.mark.futures_auth
@pytest.mark.futures_websocket
def test_subscribe_private(
    futures_api_key: str,
    futures_secret_key: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """
    Checks if the authenticated websocket client is able to subscribe
    to private feeds.
    """

    async def submit_subscription() -> None:
        async with FuturesWebsocketClientTestWrapper(
            key=futures_api_key,
            secret=futures_secret_key,
        ) as client:
            with pytest.raises(
                ValueError,
                match=r"There is no private feed that accepts products!",
            ):
                await client.subscribe(feed="fills", products=["PF_XBTUSD"])

        async with FuturesWebsocketClientTestWrapper(
            key=futures_api_key,
            secret=futures_secret_key,
        ) as client:
            await client.subscribe(feed="open_orders")
            await async_sleep(2)

            assert len(client.get_active_subscriptions()) == 1

    asyncio.run(submit_subscription())

    for expected in (
        "{'event': 'subscribed', 'feed': 'open_orders'}",
        "{'feed': 'open_orders_snapshot', 'account':",
    ):
        assert expected in caplog.text


@pytest.mark.integration
@pytest.mark.futures
@pytest.mark.futures_websocket
def test_unsubscribe_public(caplog: pytest.LogCaptureFixture) -> None:
    """
    Checks if the unauthenticated websocket client is able to unsubscribe
    from public feeds.
    """

    async def execute_unsubscribe() -> None:
        products: list[str] = ["PF_XBTUSD", "PF_SOLUSD"]
        async with FuturesWebsocketClientTestWrapper() as client:
            await client.subscribe(feed="ticker", products=products)
            await async_sleep(2)

            await client.unsubscribe(feed="ticker", products=products)
            await async_sleep(2)  # need to get the message before error

            with pytest.raises(
                TypeError,
                match=r"Parameter products must be type of list\[str\]",
            ):
                await client.unsubscribe(feed="ticker", products="PF_XBTUSD")  # type: ignore[arg-type]

        await async_sleep(4)

    asyncio.run(execute_unsubscribe())

    for expected in (
        "{'event': 'subscribed', 'feed': 'ticker', 'product_ids': ['PF_XBTUSD']}",
        "{'event': 'subscribed', 'feed': 'ticker', 'product_ids': ['PF_SOLUSD']}",
        "{'event': 'unsubscribed', 'feed': 'ticker', 'product_ids': ['PF_XBTUSD']}",
        "{'event': 'unsubscribed', 'feed': 'ticker', 'product_ids': ['PF_SOLUSD']}",
    ):
        assert expected in caplog.text


@pytest.mark.integration
@pytest.mark.futures
@pytest.mark.futures_auth
@pytest.mark.futures_websocket
def test_unsubscribe_private(
    futures_api_key: str,
    futures_secret_key: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """
    Checks if the authenticated websocket client is able to unsubscribe
    from private feeds.
    """

    async def execute_unsubscribe() -> None:
        async with FuturesWebsocketClientTestWrapper(
            key=futures_api_key,
            secret=futures_secret_key,
        ) as client:
            await client.subscribe(feed="open_orders")

            await async_sleep(2)
            await client.unsubscribe(feed="open_orders")

            with pytest.raises(
                ValueError,
                match=r"There is no private feed that accepts products!",
            ):
                await client.unsubscribe(feed="open_orders", products=["PF_XBTUSD"])

            await async_sleep(2)

    asyncio.run(execute_unsubscribe())

    for expected in (
        "{'event': 'subscribed', 'feed': 'open_orders'}",
        "{'event': 'unsubscribed', 'feed': 'open_orders'}",
    ):
        assert expected in caplog.text


@pytest.mark.integration
@pytest.mark.futures
@pytest.mark.futures_websocket
def test_get_active_subscriptions(caplog: pytest.LogCaptureFixture) -> None:
    """
    Checks the ``get_active_subscriptions`` function.
    """

    async def check_subscriptions() -> None:
        async with FuturesWebsocketClientTestWrapper() as client:
            assert client.get_active_subscriptions() == []

            await client.subscribe(feed="ticker", products=["PF_XBTUSD"])
            await async_sleep(1)
            assert len(client.get_active_subscriptions()) == 1

            await client.unsubscribe(feed="ticker", products=["PF_XBTUSD"])
            await async_sleep(1)
            assert client.get_active_subscriptions() == []

    asyncio.run(check_subscriptions())

    for expected in (
        "{'event': 'subscribed', 'feed': 'ticker', 'product_ids': ['PF_XBTUSD']}",
        "{'event': 'unsubscribed', 'feed': 'ticker', 'product_ids': ['PF_XBTUSD']}",
    ):
        assert expected in caplog.text


@pytest.mark.integration
@pytest.mark.futures
@pytest.mark.futures_auth
@pytest.mark.futures_websocket
def test_resubscribe(
    futures_api_key: str,
    futures_secret_key: str,
    caplog: pytest.LogCaptureFixture,
    mocker: MockerFixture,
) -> None:
    """
    Test that forces a reconnect by closing the connection to check if the
    authenticated feeds will be resubscribed correctly.
    """
    caplog.set_level(logging.INFO)

    async def check_resubscribe() -> None:
        async with FuturesWebsocketClientTestWrapper(
            key=futures_api_key,
            secret=futures_secret_key,
        ) as client:
            assert client.get_active_subscriptions() == []
            await async_sleep(1)

            await client.subscribe(feed="open_orders")
            await async_sleep(2)
            assert len(client.get_active_subscriptions()) == 1

            mocker.patch.object(
                client._conn,
                "_ConnectFuturesWebsocket__get_reconnect_wait",
                return_value=2,
            )

            await client._conn.close_connection()
            await async_sleep(5)
            assert len(client.get_active_subscriptions()) == 1

    asyncio.run(check_resubscribe())
    for phrase in (
        "Websocket connection established!",
        "got an exception sent 1000 (OK); then received 1000 (OK)",
        "Connection closed",
        "Recover subscriptions [{'event': 'subscribe', 'feed': 'open_orders'}]: waiting",
        "Recover subscriptions [{'event': 'subscribe', 'feed': 'open_orders'}]: done",
    ):
        assert phrase in caplog.text

    assert (
        "{'event': 'alert', 'message': 'Failed to subscribe to authenticated feed'}"
        not in caplog.text
    )


@pytest.mark.unit
@pytest.mark.futures
@pytest.mark.futures_websocket
def test_start_gives_up_when_unreachable(
    silent_server: SilentServer,
    mocker: MockerFixture,
) -> None:
    """
    Checks that a failing start raises, stops the connector and leaves the client
    able to try again.
    """
    # Longest backoff, so that waiting for the hanging connect exceeds the timeout.
    mocker.patch("kraken.futures.websocket.random", return_value=1.0)
    # One attempt per start, so the retry only connects if the counter was reset.
    mocker.patch.object(ConnectFuturesWebsocket, "MAX_RECONNECT_NUM", 2)

    async def run() -> None:
        client = FuturesWSClient(url=silent_server.address)
        assert await silent_server.expect_timeout(client.start()) == 1
        entered = client.__aenter__()  # noqa: PLC2801
        assert await silent_server.expect_timeout(entered) == 1
        # ``__aexit__`` does not run, so nothing is left for the caller to close.
        with pytest.raises(RuntimeError, match="Session is closed"):
            await client.request("GET", "/derivatives/api/v3/tickers", auth=False)

    asyncio.run(run())


@pytest.mark.unit
@pytest.mark.futures
@pytest.mark.futures_websocket
@pytest.mark.parametrize("delay", [0.3, 3], ids=["backoff", "connecting"])
def test_close_during_failing_start(silent_server: SilentServer, delay: float) -> None:
    """Checks that closing while ``start`` is still waiting does not fail."""

    async def run() -> None:
        client = FuturesWSClient(url=silent_server.address)
        starting = asyncio.create_task(client.start())
        await async_sleep(delay)
        await client.close()
        assert asyncio.all_tasks() - {starting} == {asyncio.current_task()}
        with pytest.raises(TimeoutError, match="Could not connect to the Kraken API!"):
            await asyncio.wait_for(starting, 11.5)

    asyncio.run(run())


@pytest.mark.unit
@pytest.mark.futures
@pytest.mark.futures_websocket
def test_cancelled_close_stops_connecting(silent_server: SilentServer) -> None:
    """Checks that cancelling ``close`` also cancels the connection."""

    async def run() -> None:
        client = FuturesWSClient(url=silent_server.address)
        starting = asyncio.create_task(client.start())
        await async_sleep(3)  # the connect attempt is in flight
        with pytest.raises(TimeoutError):
            await asyncio.wait_for(client.close(), 1)
        assert asyncio.all_tasks() == {asyncio.current_task(), starting}
        starting.cancel()
        with pytest.raises(RuntimeError, match="Session is closed"):
            await client.request("GET", "/derivatives/api/v3/tickers", auth=False)

    asyncio.run(run())


@pytest.mark.unit
@pytest.mark.futures
@pytest.mark.futures_websocket
def test_close_raises_callback_error(
    silent_server: SilentServer,
    mocker: MockerFixture,
) -> None:
    """
    Checks that ``close`` raises the error of a callback that fails while the
    connector reports that it gave up reconnecting.
    """
    # The connector gives up right away, without any connection attempt.
    mocker.patch.object(ConnectFuturesWebsocket, "MAX_RECONNECT_NUM", 1)

    async def run() -> None:
        reported, release = asyncio.Event(), asyncio.Event()

        async def on_message(message: dict) -> None:  # noqa: ARG001
            reported.set()
            await release.wait()
            raise ValueError("Callback failed")

        client = FuturesWSClient(url=silent_server.address, callback=on_message)
        starting = asyncio.create_task(client.start())
        await asyncio.wait_for(reported.wait(), 5)
        closing = asyncio.create_task(client.close())
        await asyncio.sleep(0)  # ``close`` is waiting for the connector
        release.set()
        with pytest.raises(ValueError, match="Callback failed"):
            await closing
        starting.cancel()
        with pytest.raises(RuntimeError, match="Session is closed"):
            await client.request("GET", "/derivatives/api/v3/tickers", auth=False)

    asyncio.run(run())


@pytest.mark.unit
@pytest.mark.futures
@pytest.mark.futures_websocket
def test_close_from_reconnect_error_callback(
    silent_server: SilentServer,
    mocker: MockerFixture,
) -> None:
    """
    Checks that ``close`` returns in the callback that reports that the connector
    gave up.
    """
    mocker.patch.object(ConnectFuturesWebsocket, "MAX_RECONNECT_NUM", 1)

    async def run() -> None:
        returned = asyncio.Event()

        async def on_message(message: dict) -> None:  # noqa: ARG001
            await client.close()
            returned.set()

        client = FuturesWSClient(url=silent_server.address, callback=on_message)
        starting = asyncio.create_task(client.start())
        await asyncio.wait_for(returned.wait(), 5)
        await async_sleep(1)
        assert asyncio.all_tasks() == {asyncio.current_task(), starting}
        assert client.exception_occur
        starting.cancel()

    asyncio.run(run())


@pytest.mark.integration
@pytest.mark.futures
@pytest.mark.futures_websocket
def test_close_while_resubscribe_awaits_challenge() -> None:
    """
    Checks that ``close`` returns while the recovery of a private subscription
    waits for the login challenge.
    """

    async def run() -> None:
        received, release = asyncio.Event(), asyncio.Event()

        async def on_message(message: dict) -> None:  # noqa: ARG001
            received.set()
            await release.wait()  # keeps the challenge unread

        client = FuturesWSClient(key="key", secret=TEST_SECRET, callback=on_message)
        client._conn.subscriptions.append({"event": "subscribe", "feed": "fills"})
        await client.start()
        await asyncio.wait_for(received.wait(), 5)
        closing = asyncio.create_task(client.close())
        await async_sleep(0)  # ``close`` is waiting for the connector
        release.set()
        await asyncio.wait_for(closing, 15)
        assert asyncio.all_tasks() == {asyncio.current_task()}

    asyncio.run(run())
