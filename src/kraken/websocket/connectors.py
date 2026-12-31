# -*- mode: python; coding: utf-8 -*-
#
# Copyright (C) 2026 Benjamin Thomas Schwertfeger
# https://github.com/btschwertfeger
#
# SPDX-License-Identifier: Apache-2.0
#

"""Provides the connection handling for Kraken's Unified WebSocket."""

from __future__ import annotations

import json
import logging
from typing import TYPE_CHECKING, Any

from kraken.spot.websocket.connectors import ConnectSpotWebsocket

if TYPE_CHECKING:
    import asyncio

LOG: logging.Logger = logging.getLogger(__name__)


def _identity(params: dict) -> tuple:
    """Returns what distinguishes one subscription from another."""
    return (
        params.get("channel"),
        params.get("asset_class"),
        params.get("symbol"),
        params.get("interval", 1),  # only ``ohlc`` has it, Kraken defaults to 1
    )


def _per_symbol(params: dict) -> list[dict]:
    """Splits the ``params`` of a request into one entry per symbol."""
    params = {key: value for key, value in params.items() if key != "token"}
    if isinstance(symbols := params.get("symbol"), list):
        return [params | {"symbol": [symbol]} for symbol in symbols]
    return [params]


class ConnectWebsocket(ConnectSpotWebsocket):
    """
    Connection that tracks the subscriptions that Kraken confirmed, in the form
    in which they were requested.

    The confirmations of the public channels omit ``asset_class``, so Kraken
    rejects them when they are replayed after a reconnect. Each confirmation is
    therefore matched to its request by ``req_id``.

    **This is an internal class and should not be used outside.**
    """

    def __init__(self: ConnectWebsocket, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        # Unanswered requests in the order sent: ((method, req_id), entries)
        self.__requests: list[tuple[tuple, list[dict]]] = []

    def add_request(self: ConnectWebsocket, message: dict) -> None:
        """
        Remembers a sent un-/subscribe request until Kraken answers it.

        :param message: The sent message, including its ``req_id``
        :type message: dict
        """
        key = (message["method"], message["req_id"])
        self.__requests.append((key, _per_symbol(message["params"])))

    async def _recover_subscriptions(
        self: ConnectWebsocket,
        event: asyncio.Event,
    ) -> None:
        """
        Subscribes the tracked subscriptions again, then sends the requests again
        that the lost connection left unanswered.
        """
        # One entry per request, as sent again, so that each response matches one.
        self.__requests = [
            (key, [entry]) for key, entries in self.__requests for entry in entries
        ]
        # Taken before the first ``await``, later requests use the new connection.
        unanswered = list(self.__requests)
        await event.wait()

        messages: list[dict] = [
            {"method": "subscribe", "params": params} for params in self._subscriptions
        ]
        messages += [
            {"method": method, "req_id": req_id, "params": params}
            for (method, req_id), entries in unanswered
            for params in entries
        ]
        token = {"token": self.ws_conn_details["token"]} if self.is_auth else {}
        for message in messages:
            LOG.info("Sending again: %s", message)
            # Not via the client, which would remember a replay as a new request.
            params = message["params"] | token
            await self.socket.send(json.dumps(message | {"params": params}))

    def _manage_subscriptions(self: ConnectWebsocket, message: dict) -> None:  # type: ignore[override]
        """Applies a confirmed request to the tracked subscriptions."""
        if message.get("method") not in {"subscribe", "unsubscribe"}:
            return

        entries = self.__pop_entries(message)
        if not message.get("success"):
            LOG.warning(message)
            return
        for entry in entries:
            self.__apply(message["method"], entry)

    def __pop_entries(self: ConnectWebsocket, message: dict) -> list[dict]:
        """Removes and returns the requested entries that ``message`` answers."""
        answered = (message["method"], message.get("req_id"))
        # Kraken names one symbol or a list of them, in ``result`` or beside it.
        # Without any, the response answers the whole request.
        symbols = message.get("result", {}).get("symbol", message.get("symbol"))
        if isinstance(symbols, str):
            symbols = [symbols]

        for position, (key, entries) in enumerate(self.__requests):
            if key != answered:
                continue
            # Entries without a symbol are those of e.g. ``instrument``, which
            # Kraken answers with ``"*"``.
            matched = [
                entry
                for entry in entries
                if symbols is None
                or "symbol" not in entry
                or entry["symbol"][0] in symbols
            ]
            if matched:
                entries[:] = [entry for entry in entries if entry not in matched]
                if not entries:
                    del self.__requests[position]
                return matched
        return []

    def __apply(self: ConnectWebsocket, method: str, entry: dict) -> None:
        """Records or forgets the subscription of a confirmed request."""
        identities = [_identity(tracked) for tracked in self._subscriptions]
        identity = _identity(entry)
        position = identities.index(identity) if identity in identities else None

        if method == "unsubscribe":
            if position is not None:
                del self._subscriptions[position]
        elif position is None:
            self._subscriptions.append(entry)
        else:
            self._subscriptions[position] = entry


__all__ = ["ConnectWebsocket"]
