# -*- mode: python; coding: utf-8 -*-
#
# Copyright (C) 2023 Benjamin Thomas Schwertfeger
# https://github.com/btschwertfeger
#
# SPDX-License-Identifier: Apache-2.0
#

"""
Module that provides the base class for the Kraken Websocket clients v2.
"""

from __future__ import annotations

import asyncio
import logging
from asyncio import sleep as async_sleep
from contextvars import Context
from typing import TYPE_CHECKING, Any, Self

from typing_extensions import deprecated

from kraken.spot import SpotAsyncClient
from kraken.spot.websocket.connectors import ConnectSpotWebsocket
from kraken.utils.utils import CONNECTION_OF, WSState

if TYPE_CHECKING:
    from collections.abc import Callable


class SpotWSClientBase(SpotAsyncClient):
    """
    This is the base class for :class:`kraken.spot.SpotWSClient`. It extends
    the REST API base class and is used to provide the base functionalities that
    are used for Kraken Websocket API v2.

    **This is an internal class and should not be used outside.**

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
    :param beta: Use the beta websocket channels (maybe not supported anymore,
        default: ``False``)
    :type beta: bool
    """

    LOG: logging.Logger = logging.getLogger(__name__)
    WS_URL: str = "wss://ws.kraken.com"
    AUTH_WS_URL: str = "wss://ws-auth.kraken.com"
    # Changing this can cause errors, as this class is designed for v2.
    API_V: str = "/v2"
    # Seams for subclasses whose endpoints differ by path and connection handling.
    PUBLIC_PATH: str = ""
    AUTH_PATH: str = ""
    CONNECTOR: type[ConnectSpotWebsocket] = ConnectSpotWebsocket

    def __init__(  # nosec: B107
        self: SpotWSClientBase,
        key: str = "",
        secret: str = "",
        callback: Callable | None = None,
        *,
        no_public: bool = False,
        rest_url: str | None = None,
        ws_url: str | None = None,
        auth_ws_url: str | None = None,
    ) -> None:
        super().__init__(key=key, secret=secret, url=rest_url)
        self.WS_URL = ws_url or self.WS_URL
        self.AUTH_WS_URL = auth_ws_url or self.AUTH_WS_URL

        self.state: WSState = WSState.INIT
        self._is_auth: bool = bool(key and secret)
        self.__callback: Callable | None = callback
        self._pub_conn: ConnectSpotWebsocket | None = None
        self._priv_conn: ConnectSpotWebsocket | None = None
        self.__prepare_connect(no_public=no_public)
        self._closing: asyncio.Task | None = None

    @property
    def exception_occur(self: SpotWSClientBase) -> bool:
        """Returns True if any connection was stopped due to an exception."""
        return (self._pub_conn is not None and self._pub_conn.exception_occur) or (
            self._priv_conn is not None and self._priv_conn.exception_occur
        )

    # --------------------------------------------------------------------------
    # Internals
    def __prepare_connect(self: SpotWSClientBase, *, no_public: bool) -> None:
        """Set up functions and attributes based on the API version."""

        # pylint: disable=invalid-name
        self.WS_URL += self.API_V + self.PUBLIC_PATH
        self.AUTH_WS_URL += self.API_V + self.AUTH_PATH

        self._pub_conn = (
            self.CONNECTOR(
                client=self,
                endpoint=self.WS_URL,
                is_auth=False,
                callback=self.__handle_message,
            )
            if not no_public
            else None
        )

        self._priv_conn = (
            self.CONNECTOR(
                client=self,
                endpoint=self.AUTH_WS_URL,
                is_auth=True,
                callback=self.__handle_message,
            )
            if self._is_auth
            else None
        )

    async def __handle_message(self: SpotWSClientBase, message: dict) -> None:
        try:
            await self.on_message(message)
        except Exception as error:  # noqa: BLE001 # pylint: disable=broad-except
            await self.on_error(error, message)

    async def start(self: SpotWSClientBase) -> None:
        """
        Method to start the websocket connection.

        :raises TimeoutError: If a public or private connection is not
            established after about 10 seconds. The client closes all its
            connections before raising.
        """
        self.state = WSState.CONNECTING
        if self._pub_conn:
            await self._pub_conn.start()
        if self._priv_conn:
            await self._priv_conn.start()

        # Wait for the connection(s) to be established ...
        timeout = 0.0
        while timeout < 10:
            public_conntection_waiting = True
            if self._pub_conn:
                if self._pub_conn.socket is not None:
                    public_conntection_waiting = False
            else:
                public_conntection_waiting = False

            private_connection_waiting = True
            if self._priv_conn:
                if self._priv_conn.socket is not None:
                    private_connection_waiting = False
            else:
                private_connection_waiting = False

            if not public_conntection_waiting and not private_connection_waiting:
                break
            await async_sleep(0.2)
            timeout += 0.2
        else:
            for connection in filter(None, (self._pub_conn, self._priv_conn)):
                await connection.cancel()
            self.state = WSState.ERROR
            raise TimeoutError("Could not connect to the Kraken API!")
        self.state = WSState.CONNECTED

    async def close(self: SpotWSClientBase) -> None:
        """
        Method to close the websocket connection.

        Called from within a callback such as :func:`on_message`, it returns
        before the connection is closed. The client closes it once the callback
        has finished.
        """
        connections = list(filter(None, (self._pub_conn, self._priv_conn)))
        for connection in connections:
            connection.keep_alive = False  # all, before waiting for any
        if CONNECTION_OF.get() is self:
            # Waiting here would wait for the callback that is calling.
            self._closing = asyncio.create_task(self.close(), context=Context())
            return
        self.state = WSState.CANCELLING
        try:
            for connection in connections:
                await connection.stop()
        finally:
            await super().close()
        self.state = WSState.CLOSED

    @deprecated(
        "The 'stop' function is deprecated and will be replaced by"
        " 'close' in a future release.",
    )
    async def stop(self: SpotWSClientBase) -> None:
        """Method to stop the websocket connection."""
        await self.close()

    async def on_message(
        self: SpotWSClientBase,
        message: dict | list,
    ) -> None:
        """
        Calls the defined callback function (if defined). In most cases you
        have to overwrite this function since it will receive all incoming
        messages that will be sent by Kraken.

        See :class:`kraken.spot.SpotWSClient` for examples to use this
        function.

        :param message: The message received sent by Kraken via the websocket connection
        :type message: dict | list
        """
        if self.__callback is not None:
            await self.__callback(message)
        else:
            self.LOG.warning(
                """
                Received message but no callback is defined! Either use a
                callback when initializing the websocket client or overload
                its ``on_message`` function.
            """,
            )
            print(message)  # noqa: T201

    async def on_error(
        self: SpotWSClientBase,
        error: Exception,
        message: dict,  # noqa: ARG002 # for overrides
    ) -> None:
        """
        Receives the errors raised by :func:`on_message`, including those of the
        callback function it calls. The client stays connected. Connection
        errors do not reach this function.

        By default, this logs the traceback, which includes the text of the
        error. It leaves out the message, since private messages hold account
        data. Override this function to handle errors yourself.

        :param error: The raised error
        :type error: Exception
        :param message: The message that was being handled
        :type message: dict

        .. code-block:: python
            :linenos:
            :caption: HowTo: Handle errors of on_message

            import logging
            from kraken.spot import SpotWSClient


            class Client(SpotWSClient):

                async def on_error(self, error, message):
                    logging.error(
                        "Failed to handle a %s message",
                        message.get("channel"),
                        exc_info=error,
                    )
        """
        self.LOG.error("Could not handle a websocket message!", exc_info=error)

    async def __aenter__(self: Self) -> Self:
        """Entrypoint for use as context manager"""
        await super().__aenter__()
        try:
            await self.start()
        except TimeoutError:
            await super().__aexit__()  # not called if entering fails
            raise
        return self

    async def __aexit__(
        self: SpotWSClientBase,
        *exc: object,
        **kwargs: Any,
    ) -> None:
        """Exit if used as context manager"""
        await super().__aexit__()
        await self.close()

    async def get_ws_token(self: SpotWSClientBase) -> dict:
        """
        Get the authentication token to establish the authenticated
        websocket connection. This is used internally and in most cases not
        needed outside.

        - https://docs.kraken.com/exchange/guides/websockets/authentication

        :returns: The authentication token
        :rtype: dict
        """
        return await self.request(  # type: ignore[return-value]
            method="POST",
            uri="/0/private/GetWebSocketsToken",
        )

    def _get_socket(
        self: SpotWSClientBase,
        *,
        private: bool,
    ) -> Any | None:  # noqa: ANN401
        """
        Returns the socket or ``None`` if not connected.

        :param private: Return the socket of the public or private connection
        :type private: bool
        :return: The socket
        """
        if private:
            return self._priv_conn.socket
        if self._pub_conn is not None:
            return self._pub_conn.socket
        raise AttributeError("Could not found any connected websocket!")

    @property
    def active_public_subscriptions(
        self: SpotWSClientBase,
    ) -> list[dict]:
        """
        Returns the active public subscriptions

        :return: List of active public subscriptions
        :rtype: list[dict]
        :raises ConnectionError: If there is no active public connection.
        """
        if self._pub_conn is not None:
            return self._pub_conn.subscriptions
        raise ConnectionError("Public connection does not exist!")

    @property
    def active_private_subscriptions(
        self: SpotWSClientBase,
    ) -> list[dict]:
        """
        Returns the active private subscriptions

        :return: List of active private subscriptions
        :rtype: list[dict]
        :raises ConnectionError: If there is no active private connection
        """
        if self._priv_conn is not None:
            return self._priv_conn.subscriptions
        raise ConnectionError("Private connection does not exist!")

    # --------------------------------------------------------------------------
    # Functions and attributes to overload

    async def send_message(
        self: SpotWSClientBase,
        *args: Any,
        **kwargs: Any,
    ) -> None:
        """
        This functions must be overloaded and should be used to send messages
        via the websocket connection(s).
        """
        raise NotImplementedError("Must be overloaded!")  # coverage: disable

    async def subscribe(
        self: SpotWSClientBase,
        *args: Any,
        **kwargs: Any,
    ) -> None:
        """
        This function must be overloaded and should be used to subscribe
        to websocket channels/feeds.
        """
        raise NotImplementedError("Must be overloaded!")  # coverage: disable

    async def unsubscribe(
        self: SpotWSClientBase,
        *args: Any,
        **kwargs: Any,
    ) -> None:
        """
        This function must be overloaded and should be used to unsubscribe
        from websocket channels/feeds.
        """
        raise NotImplementedError("Must be overloaded!")  # coverage: disable

    @property
    def public_channel_names(self: SpotWSClientBase) -> list[str]:
        """
        This function must be overloaded and return a list of names that can be
        subscribed to (for unauthenticated connections).
        """
        raise NotImplementedError("Must be overloaded!")  # coverage: disable

    @property
    def private_channel_names(self: SpotWSClientBase) -> list[str]:
        """
        This function must be overloaded and return a list of names that can be
        subscribed to (for authenticated connections).
        """
        raise NotImplementedError("Must be overloaded!")  # coverage: disable


__all__ = ["SpotWSClientBase"]
