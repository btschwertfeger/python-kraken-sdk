# -*- mode: python; coding: utf-8 -*-
#
# Copyright (C) 2023 Benjamin Thomas Schwertfeger
# https://github.com/btschwertfeger
#
# SPDX-License-Identifier: Apache-2.0
#

"""This module provides the Spot websocket client."""

from __future__ import annotations

import asyncio
import json
import warnings
from typing import TYPE_CHECKING, Any

from kraken.base_api import defined
from kraken.exceptions import KrakenAuthenticationError
from kraken.spot.websocket import SpotWSClientBase

if TYPE_CHECKING:
    from collections.abc import Callable


class SpotWSClient(SpotWSClientBase):
    """
    **This client only supports the Kraken Websocket API v2.**

    Class to access public and private/authenticated websocket connections.

    - https://docs.kraken.com/exchange/guides/websockets/introduction

    This class holds up to two websocket connections, one private and one
    public. The core functionalities are un-/subscribing to websocket feeds and
    sending messages. See :func:`kraken.spot.SpotWSClient.subscribe` and
    :func:`kraken.spot.SpotWSClientV.send_message` for more information.

    When accessing private endpoints that need authentication make sure, that
    the ``Access WebSockets API`` API key permission is set in the user's
    account. To place or cancel orders, querying ledger information or accessing
    live portfolio changes (fills, new orders, ...) there are separate
    permissions that must be enabled if required.

    :param key: API Key for the Kraken Spot API (default: ``""``)
    :type key: str, optional
    :param secret: Secret API Key for the Kraken Spot API (default: ``""``)
    :type secret: str, optional
    :param url: Set a specific URL to access the Kraken REST API
    :type url: str, optional
    :param no_public: Disables public connection (default: ``False``). If not
        set or set to ``False``, the client will create a public and a private
        connection per default. If only a private connection is required, this
        parameter should be set to ``True``.
    :param rest_url: Set a specific REST URL to access the Kraken Spot API
        (default: ``None``).
    :type rest_url: str, optional
    :param ws_url: Set a specific Websocket URL to access the Kraken Spot API
        (default: ``None``).
    :type ws_url: str, optional
    :param auth_ws_url: Set a specific Authenticated Websocket URL to access
        the Kraken Spot API (default: ``None``).

    .. code-block:: python
        :linenos:
        :caption: HowTo: Use the Kraken Spot websocket client

        import asyncio
        from kraken.spot import SpotWSClient


        class Client(SpotWSClient):

            async def on_message(self, message):
                print(message)


        async def main():
            client = Client()         # unauthenticated
            client_auth = Client(     # authenticated
                key="kraken-api-key",
                secret="kraken-secret-key"
            )
            # open the websocket connections
            await client.start()
            await auth_client.start()

            # subscribe to the desired feeds:
            await client.subscribe(
                params={"channel": "ticker", "symbol": ["BTC/USD"]}
            )
            # from now on the on_message function receives the ticker feed

            while not client.exception_occur:
                await asyncio.sleep(6)

        if __name__ == "__main__":
            try:
                asyncio.run(main())
            except KeyboardInterrupt:
                pass

    .. code-block:: python
        :linenos:
        :caption: HowTo: Use the websocket client as instance

        import asyncio
        from kraken.spot import SpotWSClient


        async def on_message(message):
            print(message)

        async def main():

            client = SpotWSClient(callback=on_message)
            await client.start()
            await client.subscribe(
                params={"channel": "ticker", "symbol": ["BTC/USD"]}
            )

            while not client.exception_occur:
                await asyncio.sleep(10)


        if __name__ == "__main__":
            try:
                asyncio.run(main())
            except KeyboardInterrupt:
                pass


    .. code-block:: python
        :linenos:
        :caption: HowTo: Use the websocket client as context manager

        import asyncio
        from kraken.spot import SpotWSClient

        async def on_message(message):
            print(message)

        async def main():
            async with SpotWSClient(
                key="api-key",
                secret="secret-key",
                callback=on_message
            ) as session:
                await session.subscribe(
                    params={"channel": "ticker", "symbol": ["BTC/USD"]}
                )

            while True
                await asyncio.sleep(6)


        if __name__ == "__main__":
            try:
                asyncio.run(main())
            except KeyboardInterrupt:
                pass

    .. code-block:: python
        :linenos:
        :caption: HowTo: How to connect to other Kraken instances

        client_auth = SpotWSClient(
            key="api-key",
            secret="secret-key",
            rest_url="https://api.vip.uat.lobster.kraken.com",
            ws_url="wss://ws.vip.uat.lobster.kraken.com",
            auth_ws_url="wss://ws-auth.vip.uat.lobster.kraken.com",
        )

    **Subscribing to the** ``level3`` **channel** requires a client pointed at
    ``wss://ws-l3.kraken.com`` instead of the default
    ``wss://ws-auth.kraken.com``, since Kraken serves ``level3`` on a dedicated
    endpoint. This means a client used for ``level3`` cannot also be used for
    ``executions`` or ``balances`` and vice versa - use a second client instance
    for that.

    .. code-block:: python
        :linenos:
        :caption: HowTo: Subscribe to the level3 channel

        client = SpotWSClient(key="api-key", secret="secret-key")
        client_level3 = SpotWSClient(
            key="api-key",
            secret="secret-key",
            auth_ws_url="wss://ws-l3.kraken.com",
        )

        await client.start()
        await client_level3.start()

        await client.subscribe(params={"channel": "executions"})
        await client_level3.subscribe(
            params={"channel": "level3", "symbol": ["BTC/USD"]}
        )
    """

    def __init__(  # nosec: B107
        self: SpotWSClient,
        key: str = "",
        secret: str = "",
        callback: Callable | None = None,
        *,
        no_public: bool = False,
        rest_url: str | None = None,
        ws_url: str | None = None,
        auth_ws_url: str | None = None,
    ) -> None:
        super().__init__(
            key=key,
            secret=secret,
            callback=callback,
            no_public=no_public,
            rest_url=rest_url,
            ws_url=ws_url,
            auth_ws_url=auth_ws_url,
        )

    async def send_message(  # noqa: C901 # pylint: disable=arguments-differ
        self: SpotWSClient,
        message: dict,
        *,
        raw: bool = False,
    ) -> None:
        """
        Sends a message via the websocket connection. For private messages
        the authentication token will be assigned automatically if
        ``raw=False``.

        The user can specify a ``req_d`` within the message to identify
        corresponding responses via websocket feed.

        :param message: The information to send
        :type message: dict
        :param raw: If set to ``True`` the ``message`` will be sent directly.
        :type raw: bool, optional

        The following examples demonstrate how to use the
        :func:`kraken.spot.SpotWSClient.send_message` function. The
        client must be instantiated as described in
        :class:`kraken.spot.SpotWSClient` where ``client`` uses
        public connections (without authentication) and ``client_auth`` must
        be instantiated using valid credentials since only this way placing or
        canceling orders can be done.

        **Please note that the send_message function will automatically
        pass the authentication token (except for the case if** ``raw=True``
        **).**

        **Placing orders** using an authenticated websocket connection can be
        easily done as shown in the example below. See
        https://docs.kraken.com/exchange/api-reference/spot-websocket-v2/add_order to retrieve more
        information about the available parameters.

        .. code-block:: python
            :linenos:
            :caption: Spot Websocket: Place a new order

            >>> await client_auth.send_message(
            ...     message={
            ...         "method": "add_order",
            ...         "params": {
            ...             "limit_price": 1234.56,
            ...             "order_type": "limit",
            ...             "order_userref": 123456789,
            ...             "order_qty": 1.0,
            ...             "side": "buy",
            ...             "symbol": "BTC/USD",
            ...         },
            ...     }
            ... )

        **Placing orders as batch** can be done by passing ``batch_add`` as
        method. Its parameters and limitations are described in
        https://docs.kraken.com/exchange/api-reference/spot-websocket-v2/batch_add.

        .. code-block:: python
            :linenos:
            :caption: Spot Websocket: Placing orders as batch

            >>> await client_auth.send_message(
            ...     message={
            ...         "method": "batch_add",
            ...         "params": {
            ...             "orders": [
            ...                 {
            ...                     "limit_price": 1000.23,
            ...                     "order_qty": 1,
            ...                     "order_type": "limit",
            ...                     "order_userref": 123456789,
            ...                     "side": "buy",
            ...                 },
            ...                 {
            ...                     "limit_price": 500.21,
            ...                     "order_qty": 2.12345,
            ...                     "order_type": "limit",
            ...                     "cl_ord_id": "my-client-order-id",
            ...                     "side": "sell",
            ...                     "stp_type": "cancel_both",
            ...                 },
            ...             ],
            ...             "symbol": "BTC/USD",
            ...             "validate": True,
            ...         },
            ...     }
            ... )

        **Cancel orders as batch** is available using the ``batch_cancel``
        method as described in
        https://docs.kraken.com/exchange/api-reference/spot-websocket-v2/batch_cancel.

        .. code-block:: python
            :linenos:
            :caption: Spot Websocket: Cancel orders as batch

            >>> await client_auth.send_message(
            ...     message={
            ...         "method": "batch_cancel",
            ...         "params": {
            ...             "orders": [
            ...                 "123456789",
            ...                 "212345679",
            ...                 "ORDER-ID123-4567890"
            ...             ],
            ...         },
            ...     }
            ... )

        **Cancel all orders** can be used as the name suggests - to cancel
        all open orders (see
        https://docs.kraken.com/exchange/api-reference/spot-websocket-v2/cancel_all).

        .. code-block:: python
            :linenos:
            :caption: Spot Websocket: Cancel all orders

            >>> await client_auth.send_message(
            ...     message={
            ...         "method": "cancel_all",
            ...     }
            ... )

        **Death Man's Switch** is a useful utility to reduce the risk of losses
        due to network fuck-ups since it will cancel all orders if the call
        was not received by Kraken within a certain amount of time. See
        https://docs.kraken.com/exchange/api-reference/spot-websocket-v2/cancel_after for more
        information.

        .. code-block:: python
            :linenos:
            :caption: Spot Websocket: Death Man's Switch / cancel_all_orders_after

            >>> await client_auth.send_message(
            ...     message={
            ...         "method": "cancel_all_orders_after",
            ...         "params": {"timeout": 60},
            ...     }
            ... )

        **Canceling orders** is a common task during trading and can be done
        as described in
        https://docs.kraken.com/exchange/api-reference/spot-websocket-v2/cancel_order.

        .. code-block:: python
            :linenos:
            :caption: Spot Websocket: Cancel order(s)

            >>> await client_auth.send_message(
            ...     message={
            ...         "method": "cancel_order",
            ...         "params": {
            ...             "order_id": ["ORDER-ID123-456789", "ORDER-ID123-987654"],
            ...         },
            ...     }
            ... )

        **Amending orders** can be done as shown in the example below. See
        https://docs.kraken.com/exchange/api-reference/spot-websocket-v2/amend_order for more information.

        .. code-block:: python
            :linenos:
            :caption: Spot Websocket: Amend order

            >>> await client_auth.send_message(
            ...     message={
            ...         "method": "amend_order",
            ...         "params": {
            ...             "order_id": "ORDER-ID123-456789",
            ...             "order_qty": 2.5,
            ...             "symbol": "BTC/USD",
            ...         },
            ...     }
            ... )

        **Subscribing** to websocket feeds can be done using the send_message
        function but it is recommended to use
        :func:`kraken.spot.SpotWSClient.subscribe` instead.

        .. code-block:: python
            :linenos:
            :caption: Spot Websocket: Subscribe to a websocket feed

            >>> await client.send_message(
            ...     message={
            ...         "method": "subscribe",
            ...         "params": {"channel": "book", "snapshot": False, "symbol": ["BTC/USD"]},
            ...     }
            ... )
        """
        if not isinstance(message, dict):
            raise TypeError("The ``message`` must be type dict!")

        if not message.get("method") or not isinstance(message["method"], str):
            raise TypeError(
                "The message must contain the ``method`` key with a valid string!",
            )

        if message["method"] == "edit_order":
            warnings.warn(
                "Kraken decommissions the 'edit_order' method on 1 February 2027."
                " Use 'amend_order' instead.",
                category=DeprecationWarning,
                stacklevel=2,
            )

        # includes also unsubscribe
        if "subscribe" in message["method"]:
            if not message.get("params") or not isinstance(message["params"], dict):
                raise TypeError(
                    "The message must contain the ``params`` key with a value as type dict!",
                )
            if not message["params"].get("channel") or not isinstance(
                message["params"]["channel"],
                str,
            ):
                raise TypeError(
                    "The message must contain the ``params`` key that points to"
                    " a dictionary containing the ``channel`` key with a valid"
                    " string!",
                )

        # ----------------------------------------------------------------------

        private: bool = (message["method"] in self.private_methods) or (
            "subscribe" in message["method"]
            and message["params"]
            and message["params"]["channel"] in self.private_channel_names
        )
        if private and not self._is_auth:
            raise KrakenAuthenticationError

        retries: int = 0
        socket: Any = self._get_socket(private=private)
        while not socket and retries < 12:
            retries += 1
            socket = self._get_socket(private=private)
            await asyncio.sleep(0.4 * retries)

        if retries == 12 and not socket:
            raise TimeoutError("Could not retrieve the desired websocket connection!")

        # ----------------------------------------------------------------------

        if raw:
            await socket.send(json.dumps(message))
            return

        # ----------------------------------------------------------------------

        if private:
            # Copy, so that the token does not end up in the caller's dicts.
            message = {
                **message,
                "params": {
                    **(message.get("params") or {}),
                    "token": self._priv_conn.ws_conn_details["token"],
                },
            }

        await socket.send(json.dumps(message))

    async def subscribe(  # pylint: disable=arguments-differ
        self: SpotWSClient,
        params: dict,
        req_id: int | None = None,
    ) -> None:
        """
        Subscribe to a channel/feed

        Success or failures are sent over the websocket connection and can be
        received via the on_message or callback function.

        When accessing private endpoints and subscription feeds that need
        authentication make sure that the ``Access WebSockets API`` API key
        permission is set in the users Kraken account.

        **Please note** that this function automatically assigns the ``method``
        key and sets its value to ``subscribe``. The authentication token is
        also assigned automatically, so only the ``params`` are needed here.

        :param params: The subscription message
        :type params: dict
        :param req_id: Identification number that will be added to the
            response message sent by the websocket feed.
        :type req_id: int, optional

        Initialize your client as described in
        :class:`kraken.spot.SpotWSClient` to run the following example:

        .. code-block:: python
            :linenos:
            :caption: Spot Websocket: Subscribe to a websocket feed

            >>> await client.subscribe(
            ...     params={"channel": "ticker", "symbol": ["BTC/USD"]}
            ... )

        """
        payload: dict = {"method": "subscribe"}
        if defined(req_id):
            payload["req_id"] = req_id

        payload["params"] = params

        await self.send_message(message=payload)

    async def unsubscribe(  # pylint: disable=arguments-differ
        self: SpotWSClient,
        params: dict,
        req_id: int | None = None,
    ) -> None:
        """
        Unsubscribe from a channel/feed

        Success or failures are sent via the websocket connection and can be
        received via the on_message or callback function.

        When accessing private endpoints and subscription feeds that need
        authentication make sure, that the ``Access WebSockets API`` API key
        permission is set in the users Kraken account.

        :param params: The un-subscription message (only the params part)
        :type params: dict

        Initialize your client as described in
        :class:`kraken.spot.SpotWSClient` to run the following example:

        .. code-block:: python
            :linenos:
            :caption: Spot Websocket: Unsubscribe from a websocket feed

            >>> await client.unsubscribe(
            ...     params={"channel": "ticker", "symbol": ["BTC/USD"]}
            ... )
        """
        payload: dict = {"method": "unsubscribe"}
        if defined(req_id):
            payload["req_id"] = req_id

        payload["params"] = params

        await self.send_message(message=payload)

    @property
    def public_channel_names(self: SpotWSClient) -> list[str]:
        """
        Returns the list of valid values for ``channel`` when un-/subscribing
        from/to public feeds without authentication.

        Override this property if the exchange supports additional public
        channels.

        The available public channels are listed below:

        - `book <https://docs.kraken.com/exchange/api-reference/spot-websocket-v2/book>`_
        - `instrument <https://docs.kraken.com/exchange/api-reference/spot-websocket-v2/instrument>`_
        - `ohlc <https://docs.kraken.com/exchange/api-reference/spot-websocket-v2/ohlc>`_
        - `ticker <https://docs.kraken.com/exchange/api-reference/spot-websocket-v2/ticker>`_
        - `trade <https://docs.kraken.com/exchange/api-reference/spot-websocket-v2/trade>`_

        :return: List of available public channel names
        :rtype: list[str]
        """
        return ["book", "instrument", "ohlc", "ticker", "trade"]

    @property
    def private_channel_names(self: SpotWSClient) -> list[str]:
        """
        Returns the list of valid values for ``channel`` when un-/subscribing
        from/to private feeds that need authentication.

        Override this property if the exchange supports additional private
        channels.

        - `executions <https://docs.kraken.com/exchange/api-reference/spot-websocket-v2/executions>`_
        - `balances <https://docs.kraken.com/exchange/api-reference/spot-websocket-v2/balances>`_
        - `level3 <https://docs.kraken.com/exchange/api-reference/spot-websocket-v2/level3>`_

        **Note:** ``level3`` is served on a different endpoint
        (``wss://ws-l3.kraken.com``) than ``executions`` and ``balances``
        (``wss://ws-auth.kraken.com``). A client instance connects to only one
        authenticated endpoint, so subscribing to ``level3`` requires a
        separate client instantiated with ``auth_ws_url="wss://ws-l3.kraken.com"``.
        See :class:`kraken.spot.SpotWSClient` for an example.

        :return: List of available private channel names
        :rtype: list[str]
        """
        return ["executions", "balances", "level3"]

    @property
    def private_methods(self: SpotWSClient) -> list[str]:
        """
        Returns the list of available methods - parameters are  similar to the
        REST API trade methods.

        The available methods and their documentation are listed below (as of
        June 2023):

        - `add_group <https://docs.kraken.com/exchange/api-reference/spot-websocket-v2/add_group>`_
        - `add_order <https://docs.kraken.com/exchange/api-reference/spot-websocket-v2/add_order>`_
        - `amend_order` <https://docs.kraken.com/exchange/api-reference/spot-websocket-v2/amend_order>`_
        - `cancel_group <https://docs.kraken.com/exchange/api-reference/spot-websocket-v2/cancel_group>`_
        - `cancel_order <https://docs.kraken.com/exchange/api-reference/spot-websocket-v2/cancel_order>`_
        - `cancel_all <https://docs.kraken.com/exchange/api-reference/spot-websocket-v2/cancel_all>`_
        - `cancel_all_orders_after <https://docs.kraken.com/exchange/api-reference/spot-websocket-v2/cancel_after>`_
        - `batch_order <https://docs.kraken.com/exchange/api-reference/spot-websocket-v2/batch_add>`_
        - `batch_cancel <https://docs.kraken.com/exchange/api-reference/spot-websocket-v2/batch_cancel>`_
        - `edit_order <https://docs.kraken.com/exchange/api-reference/spot-websocket-v2/edit_order>`_

        .. deprecated::
            Kraken decommissions ``edit_order`` on 1 February 2027. Use
            ``amend_order`` instead.

        :return: List of available methods
        :rtype: list[str]
        """
        return [
            "add_group",
            "add_order",
            "amend_order",
            "batch_add",
            "batch_cancel",
            "cancel_all",
            "cancel_all_orders_after",
            "cancel_group",
            "cancel_order",
            "edit_order",
        ]


__all__ = ["SpotWSClient"]
