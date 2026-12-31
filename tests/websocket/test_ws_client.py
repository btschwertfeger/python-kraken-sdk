# -*- mode: python; coding: utf-8 -*-
#
# Copyright (C) 2026 Benjamin Thomas Schwertfeger
# https://github.com/btschwertfeger
#
# SPDX-License-Identifier: Apache-2.0
#

"""
Tests for the client of Kraken's Unified WebSocket against the live API.

The private tests place no orders.
"""

from __future__ import annotations

import asyncio
import json
from operator import itemgetter
from typing import TYPE_CHECKING, Any, Self

import pytest

from kraken.exceptions import KrakenAuthenticationError
from kraken.websocket import WSClient

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable

SYMBOL = "PF_XBTUSD"
OTHER_SYMBOL = "PF_ETHUSD"
DERIVATIVES = {"asset_class": "derivatives"}
OHLC = DERIVATIVES | {"channel": "ohlc", "symbol": [SYMBOL]}


class Client(WSClient):
    """Collects the received messages."""

    def __init__(self: Client, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.messages: list[dict] = []

    async def on_message(self: Client, message: dict) -> None:
        self.messages.append(message)

    def responses(self: Client) -> list[dict]:
        """Returns the responses to un-/subscribe requests."""
        return [
            message
            for message in self.messages
            if message.get("method") in {"subscribe", "unsubscribe"}
        ]


@pytest.fixture
async def auth_client(request: pytest.FixtureRequest) -> AsyncIterator[Client]:
    """
    A connected client with keys, holding a public and a private connection.
    Reading the keys here keeps them out of the test arguments, which pytest
    prints on failure.
    """
    async with Client(
        key=request.getfixturevalue("spot_api_key"),
        secret=request.getfixturevalue("spot_secret_key"),
    ) as client:
        yield client


async def wait_until(predicate: Callable[[], bool]) -> None:
    """Polls until ``predicate`` is true."""
    async with asyncio.timeout(20):
        while not predicate():
            await asyncio.sleep(0.1)


async def wait_for_responses(client: Client, count: int) -> list[dict]:
    """Waits for at least ``count`` responses and returns all of them."""
    await wait_until(lambda: len(client.responses()) >= count)
    return client.responses()


async def send_request(
    client: Client,
    method: str,
    params: dict,
    *,
    responses: int = 1,
    req_id: int | None = None,
) -> list[dict]:
    """Sends an un-/subscribe request and returns the responses to it."""
    before = len(client.responses())
    await getattr(client, method)(params=params, req_id=req_id)
    return (await wait_for_responses(client, before + responses))[before:]


async def drop_connection(client: Client, *, private: bool = False) -> None:
    """Forces a reconnect and forgets the messages received so far."""
    client.messages.clear()
    # The public interface offers no way to drop a connection.
    connection = client._priv_conn if private else client._pub_conn
    await connection.close_connection()


def errors(responses: list[dict]) -> list[str | None]:
    """
    Returns the errors of the rejected requests. Private tests assert on these,
    since full messages would end up in public CI logs.
    """
    return [response.get("error") for response in responses if not response["success"]]


def unordered(subscriptions: list[dict]) -> list[dict]:
    """Sorts subscriptions, since Kraken may confirm them in any order."""
    return sorted(subscriptions, key=lambda item: json.dumps(item, sort_keys=True))


def per_symbol(params: dict) -> list[dict]:
    """Returns the subscriptions that a request for several symbols results in."""
    return [params | {"symbol": [symbol]} for symbol in params["symbol"]]


async def assert_subscribed(
    client: Client,
    subscriptions: list[dict],
    *,
    private: bool = False,
) -> None:
    """Waits for one successful response per subscription and checks the tracked ones."""
    failed = errors(await wait_for_responses(client, len(subscriptions)))
    assert not failed, failed
    tracked = (
        client.active_private_subscriptions
        if private
        else client.active_public_subscriptions
    )
    assert unordered(tracked) == unordered(subscriptions)


# ----------------------------------------------------------------------


@pytest.mark.integration
@pytest.mark.spot
@pytest.mark.spot_websocket
class TestWSClientPublic:
    """Tests of the public channels."""

    @pytest.mark.parametrize("channel", ["executions", "ledgers"])
    async def test_private_channel_needs_keys(self: Self, channel: str) -> None:
        """Checks that a client without keys refuses to subscribe a private channel."""
        async with Client() as client:
            with pytest.raises(KrakenAuthenticationError):
                await client.subscribe(params={"channel": channel})

    async def test_order_method_needs_keys(self: Self) -> None:
        """Checks that a client without keys refuses to send an order."""
        async with Client() as client:
            with pytest.raises(KrakenAuthenticationError):
                await client.send_message(message={"method": "add_order"})

    async def test_callback_receives_messages(self: Self) -> None:
        """Checks that the ``callback`` argument receives the messages."""
        messages: asyncio.Queue[dict] = asyncio.Queue()

        # ``Client`` overrides ``on_message``, which would bypass the callback.
        async with WSClient(callback=messages.put):
            await asyncio.wait_for(messages.get(), timeout=20)

    async def test_reconnect_restores_subscriptions(self: Self) -> None:
        """
        Checks that each public channel can be subscribed, and that a reconnect
        brings back the subscriptions including their ``asset_class``.
        """
        subscriptions = [
            DERIVATIVES | {"channel": "ticker", "symbol": [SYMBOL]},
            DERIVATIVES | {"channel": "book", "symbol": [SYMBOL], "depth": 25},
            DERIVATIVES | {"channel": "trade", "symbol": [SYMBOL]},
            DERIVATIVES | {"channel": "ohlc", "symbol": [SYMBOL], "interval": 5},
            DERIVATIVES | {"channel": "instrument"},
            DERIVATIVES | {"channel": "rfqs"},
        ]

        async with Client() as client:
            for params in subscriptions:
                await client.subscribe(params=params)
            await assert_subscribed(client, subscriptions)

            await drop_connection(client)
            await assert_subscribed(client, subscriptions)

    async def test_rejected_resubscribe_keeps_subscription(self: Self) -> None:
        """
        Checks that a rejected request for an already subscribed book leaves the
        tracked subscription as it was.
        """
        book = DERIVATIVES | {"channel": "book", "symbol": [SYMBOL]}

        async with Client() as client:
            await send_request(client, "subscribe", book | {"depth": 10})
            rejected = await send_request(client, "subscribe", book | {"depth": 25})

            assert errors(rejected), rejected
            assert client.active_public_subscriptions == [book | {"depth": 10}]

    async def test_retry_with_own_req_id(self: Self) -> None:
        """
        Checks that a rejected request tracks nothing, that its retry is tracked
        as retried, and that the ``req_id`` of the caller comes back unchanged.
        """
        ticker = {"channel": "ticker", "symbol": [SYMBOL, OTHER_SYMBOL]}
        retry = DERIVATIVES | ticker

        async with Client() as client:
            rejected = await send_request(client, "subscribe", ticker, req_id=1)
            assert client.active_public_subscriptions == []

            confirmed = await send_request(
                client,
                "subscribe",
                retry,
                responses=2,
                req_id=1,
            )
            assert [
                (response["req_id"], response["success"])
                for response in rejected + confirmed
            ] == [(1, False), (1, True), (1, True)]
            assert unordered(client.active_public_subscriptions) == unordered(
                per_symbol(retry),
            )

    async def test_partial_rejection_tracks_accepted_symbol(self: Self) -> None:
        """Checks that a partially rejected request tracks the accepted symbol only."""
        trade = DERIVATIVES | {"channel": "trade", "symbol": [SYMBOL, "pf_ethusd"]}

        async with Client() as client:
            responses = await send_request(client, "subscribe", trade, responses=2)

            assert len(errors(responses)) == 1, responses
            assert client.active_public_subscriptions == [trade | {"symbol": [SYMBOL]}]

    @pytest.mark.parametrize(
        ("subscriptions", "unsubscription", "remaining"),
        [
            pytest.param(
                [OHLC | {"interval": 5}, OHLC | {"interval": 1}],
                OHLC,  # without ``interval``, which defaults to 1
                OHLC | {"interval": 5},
                id="ohlc-interval",
            ),
            pytest.param(
                [DERIVATIVES | {"channel": "ticker", "symbol": [SYMBOL, OTHER_SYMBOL]}],
                DERIVATIVES | {"channel": "ticker", "symbol": [SYMBOL]},
                DERIVATIVES | {"channel": "ticker", "symbol": [OTHER_SYMBOL]},
                id="ticker-symbol",
            ),
        ],
    )
    async def test_unsubscribe_removes_matching_subscription(
        self: Self,
        subscriptions: list[dict],
        unsubscription: dict,
        remaining: dict,
    ) -> None:
        """Checks that unsubscribing removes the matching subscription only."""
        async with Client() as client:
            for params in subscriptions:
                await client.subscribe(params=params)
            await assert_subscribed(
                client,
                [entry for params in subscriptions for entry in per_symbol(params)],
            )

            response = await send_request(client, "unsubscribe", unsubscription)

            assert not errors(response), response
            assert client.active_public_subscriptions == [remaining]

    async def test_spot_symbols_are_tracked_per_symbol(self: Self) -> None:
        """
        Checks that one request for several spot symbols, which Kraken confirms
        at once, is tracked and restored per symbol, and can be unsubscribed.
        """
        trade = {
            "channel": "trade",
            "asset_class": "spot",
            "symbol": ["BTC/USD", "ETH/USD"],
        }

        async with Client() as client:
            response = await send_request(client, "subscribe", trade)
            assert not errors(response), response
            assert unordered(client.active_public_subscriptions) == unordered(
                per_symbol(trade),
            )

            await drop_connection(client)
            await assert_subscribed(client, per_symbol(trade))

            response = await send_request(client, "unsubscribe", trade)
            assert not errors(response), response
            assert client.active_public_subscriptions == []


@pytest.mark.integration
@pytest.mark.spot
@pytest.mark.spot_auth
@pytest.mark.spot_websocket
class TestWSClientPrivate:
    """Tests of the private channels, they need Spot API keys."""

    @pytest.mark.parametrize(
        "params",
        [
            {"channel": "executions", "asset_class": "derivatives"},
            {"channel": "balances"},
            {"channel": "margin", "asset_class": "derivatives"},
            {"channel": "positions", "asset_class": "derivatives"},
            {"channel": "preferences"},
            {"channel": "quotes", "asset_class": "derivatives"},
            {"channel": "level3", "asset_class": "derivatives", "symbol": [SYMBOL]},
        ],
        ids=itemgetter("channel"),
    )
    async def test_subscribe(self: Self, auth_client: Client, params: dict) -> None:
        """Checks that the authenticated connection serves and drops the channel."""
        await auth_client.subscribe(params=params)
        await assert_subscribed(auth_client, [params], private=True)

        failed = errors(await send_request(auth_client, "unsubscribe", params))
        assert not failed, failed
        assert auth_client.active_private_subscriptions == []

    async def test_reconnect_restores_subscriptions(
        self: Self,
        auth_client: Client,
    ) -> None:
        """
        Checks that reconnects of both connections bring back the public and
        private subscriptions, and that private data arrives again.
        """
        public = [DERIVATIVES | {"channel": "ticker", "symbol": [SYMBOL]}]
        private = [DERIVATIVES | {"channel": "executions"}, {"channel": "balances"}]

        for params in public + private:
            await auth_client.subscribe(params=params)
        await wait_for_responses(auth_client, len(public + private))

        await drop_connection(auth_client)
        await drop_connection(auth_client, private=True)

        # The tracked lists survive a reconnect, only new responses prove that
        # the client subscribed again.
        await wait_for_responses(auth_client, len(public + private))
        await assert_subscribed(auth_client, public)
        await assert_subscribed(auth_client, private, private=True)
        await wait_until(
            lambda: {"executions", "balances"}
            <= {
                message.get("channel")
                for message in auth_client.messages
                if message.get("type") == "snapshot"
            },
        )
