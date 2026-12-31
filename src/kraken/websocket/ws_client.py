# -*- mode: python; coding: utf-8 -*-
#
# Copyright (C) 2026 Benjamin Thomas Schwertfeger
# https://github.com/btschwertfeger
#
# SPDX-License-Identifier: Apache-2.0
#

"""This module provides the client for Kraken's Unified WebSocket."""

from __future__ import annotations

from itertools import count
from typing import TYPE_CHECKING, Any

from kraken.spot import SpotWSClient
from kraken.websocket.connectors import ConnectWebsocket

if TYPE_CHECKING:
    from collections.abc import Iterator


class WSClient(SpotWSClient):
    """
    Client for Kraken's `Unified WebSocket
    <https://docs.kraken.com/exchange/api-reference/unified-websocket>`__, which
    serves Derivatives and, as Kraken plans it, Spot from Q1 2027.

    It is used like :class:`kraken.spot.SpotWSClient`, takes the same
    parameters, and authenticates with Spot API keys that have the ``Access
    WebSockets API`` permission, also for Derivatives. One authenticated client
    holds a public and a private connection.

    Pass ``asset_class`` (``"spot"`` or ``"derivatives"``) in ``params``
    wherever Kraken requires it, the client adds no default. The account-wide
    ``balances`` and ``ledgers`` channels reject it.

    ``ws_url`` and ``auth_ws_url`` take the host only, the client appends
    ``/v2/public`` and ``/v2/private``.

    After a reconnect, the client sends the subscriptions that Kraken confirmed
    again, in the form in which you requested them, one per symbol and without a
    ``req_id``. A subscription stays tracked if Kraken rejects it then.
    Afterwards, the client sends the un-/subscribe requests again that Kraken
    had not answered, also one per symbol and with their ``req_id``. To match
    the responses, it adds a ``req_id`` to un-/subscribe messages that have
    none.

    The client maintains no local order book.

    .. code-block:: python
        :linenos:
        :caption: HowTo: Use the client of the Unified WebSocket

        import asyncio
        from kraken.websocket import WSClient

        async def on_message(message):
            print(message)

        async def main():
            async with WSClient(
                key="spot-api-key",
                secret="spot-secret-key",
                callback=on_message,
            ) as client:
                await client.subscribe(
                    params={
                        "channel": "ticker",
                        "asset_class": "derivatives",
                        "symbol": ["PF_XBTUSD"],
                    }
                )
                await client.subscribe(
                    params={"channel": "executions", "asset_class": "derivatives"}
                )

                while not client.exception_occur:
                    await asyncio.sleep(6)

        if __name__ == "__main__":
            asyncio.run(main())
    """

    WS_URL: str = "wss://uws.kraken.com"
    AUTH_WS_URL: str = "wss://uws.kraken.com"
    PUBLIC_PATH: str = "/public"
    AUTH_PATH: str = "/private"
    CONNECTOR = ConnectWebsocket
    _pub_conn: ConnectWebsocket | None
    _priv_conn: ConnectWebsocket | None

    def __init__(self: WSClient, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        # Starts high to stay clear of the values that callers pick.
        self.__req_ids: Iterator[int] = count(2**32)

    async def send_message(  # pylint: disable=arguments-differ
        self: WSClient,
        message: dict,
        *,
        raw: bool = False,
    ) -> None:
        """
        Sends a message via the websocket connection. Private messages get the
        authentication token assigned automatically if ``raw=False``.

        :param message: The information to send
        :type message: dict
        :param raw: If set to ``True`` the ``message`` will be sent directly.
        :type raw: bool, optional

        .. code-block:: python
            :linenos:
            :caption: Unified WebSocket: Place a new order

            >>> await client_auth.send_message(
            ...     message={
            ...         "method": "add_order",
            ...         "params": {
            ...             "asset_class": "derivatives",
            ...             "order_type": "limit",
            ...             "side": "buy",
            ...             "order_qty": 1.0,
            ...             "limit_price": 1234.5,
            ...             "symbol": "PF_XBTUSD",
            ...         },
            ...     }
            ... )
        """
        params = message.get("params") if isinstance(message, dict) else None
        if not isinstance(params, dict) or message.get("method") not in {
            "subscribe",
            "unsubscribe",
        }:
            await super().send_message(message, raw=raw)
            return

        message = {"req_id": next(self.__req_ids)} | message
        await super().send_message(message, raw=raw)

        private = params["channel"] in self.private_channel_names
        connection = self._priv_conn if private else self._pub_conn
        connection.add_request(message)

    @property
    def public_channel_names(self: WSClient) -> list[str]:
        """
        Returns the list of valid values for ``channel`` when un-/subscribing
        from/to public feeds without authentication.

        - `book <https://docs.kraken.com/exchange/api-reference/unified-ws/book>`__
        - `instrument <https://docs.kraken.com/exchange/api-reference/unified-ws/instrument>`__
        - `ohlc <https://docs.kraken.com/exchange/api-reference/unified-ws/ohlc>`__
        - `ticker <https://docs.kraken.com/exchange/api-reference/unified-ws/ticker>`__
        - `trade <https://docs.kraken.com/exchange/api-reference/unified-ws/trade>`__
        - `rfqs <https://docs.kraken.com/exchange/api-reference/unified-ws/rfqs>`__

        :return: List of available public channel names
        :rtype: list[str]
        """
        return ["book", "instrument", "ohlc", "ticker", "trade", "rfqs"]

    @property
    def private_channel_names(self: WSClient) -> list[str]:
        """
        Returns the list of valid values for ``channel`` when un-/subscribing
        from/to private feeds that need authentication.

        - `executions <https://docs.kraken.com/exchange/api-reference/unified-ws/executions>`__
        - `balances <https://docs.kraken.com/exchange/api-reference/unified-ws/balances>`__
        - `ledgers <https://docs.kraken.com/exchange/api-reference/unified-ws/ledgers>`__
        - `margin <https://docs.kraken.com/exchange/api-reference/unified-ws/margin>`__
        - `positions <https://docs.kraken.com/exchange/api-reference/unified-ws/positions>`__
        - `preferences <https://docs.kraken.com/exchange/api-reference/unified-ws/preferences>`__
        - `quotes <https://docs.kraken.com/exchange/api-reference/unified-ws/quotes>`__
        - `level3 <https://docs.kraken.com/exchange/api-reference/unified-ws/level3>`__

        :return: List of available private channel names
        :rtype: list[str]
        """
        return [
            "executions",
            "balances",
            "ledgers",
            "margin",
            "positions",
            "preferences",
            "quotes",
            "level3",
        ]

    @property
    def private_methods(self: WSClient) -> list[str]:
        """
        Returns the list of methods that are sent over the authenticated
        connection.

        - `add_order <https://docs.kraken.com/exchange/api-reference/unified-ws/add_order>`__
        - `amend_order <https://docs.kraken.com/exchange/api-reference/unified-ws/amend_order>`__
        - `cancel_order <https://docs.kraken.com/exchange/api-reference/unified-ws/cancel_order>`__
        - `cancel_all <https://docs.kraken.com/exchange/api-reference/unified-ws/cancel_all>`__
        - `cancel_all_orders_after <https://docs.kraken.com/exchange/api-reference/unified-ws/cancel_after>`__
        - `batch_add <https://docs.kraken.com/exchange/api-reference/unified-ws/batch_add>`__
        - `batch_cancel <https://docs.kraken.com/exchange/api-reference/unified-ws/batch_cancel>`__
        - `set_preference <https://docs.kraken.com/exchange/api-reference/unified-ws/set_preference>`__

        :return: List of available methods
        :rtype: list[str]
        """
        return [
            "add_order",
            "amend_order",
            "batch_add",
            "batch_cancel",
            "cancel_all",
            "cancel_all_orders_after",
            "cancel_order",
            "set_preference",
        ]


__all__ = ["WSClient"]
