# -*- mode: python; coding: utf-8 -*-
#
# Copyright (C) 2026 Benjamin Thomas Schwertfeger
# https://github.com/btschwertfeger
#
# SPDX-License-Identifier: Apache-2.0
#

"""Module that implements helpers for the Unified WebSocket client tests."""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING, Any

from kraken.websocket import WSClient

if TYPE_CHECKING:
    from collections.abc import Callable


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


def abort_connection(client: Client, *, private: bool = False) -> None:
    """
    Cuts a connection without reading from it anymore, so that requests sent right
    before stay unanswered. Forgets the messages received so far.
    """
    client.messages.clear()
    connection = client._priv_conn if private else client._pub_conn
    connection.socket.transport.abort()


def abort_after_recovery(client: Client) -> None:
    """Aborts the next public connection too, right after it sent everything again."""
    connection = client._pub_conn
    recover = connection._recover_subscriptions

    async def recover_and_abort(event: asyncio.Event) -> None:
        del connection._recover_subscriptions
        await recover(event)
        abort_connection(client)

    connection._recover_subscriptions = recover_and_abort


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
