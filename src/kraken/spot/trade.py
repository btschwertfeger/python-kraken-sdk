# -*- mode: python; coding: utf-8 -*-
#
# Copyright (C) 2023 Benjamin Thomas Schwertfeger
# https://github.com/btschwertfeger
#
# SPDX-License-Identifier: Apache-2.0
#

"""Module that implements the Kraken Trade Spot client"""

from __future__ import annotations

import warnings
from decimal import Decimal
from functools import lru_cache
from math import floor
from typing import Self

from kraken.base_api import SpotClient, defined, ensure_string
from kraken.spot.market import Market
from kraken.utils.utils import deprecated

_CONDITIONAL_CLOSE_DEPRECATION = (
    "Kraken decommissions conditional close orders on 1 February 2027. Use the"
    " 'AddGroup' endpoint through 'request' instead."
)


class Trade(SpotClient):
    """
    Class that implements the Kraken Trade Spot client.

    .. note::

        This class is kept for backward compatibility. It receives bug fixes
        and Kraken-driven deprecations only. Use
        :func:`kraken.base_api.SpotClient.request` for new endpoints and parameters.

    :param key: Spot API public key (default: ``""``)
    :type key: str, optional
    :param secret: Spot API secret key (default: ``""``)
    :type secret: str, optional
    :param url: The URL to access the Kraken API (default: https://api.kraken.com)
    :type url: str, optional
    :param proxy: proxy URL, may contain authentication information
    :type proxy: str, optional

    .. code-block:: python
        :linenos:
        :caption: Spot Trade: Create the trade client

        >>> from kraken.spot import Trade
        >>> trade = Trade() # unauthenticated
        >>> auth_trade = Trade(key="api-key", secret="secret-key") # authenticated

    .. code-block:: python
        :linenos:
        :caption: Spot Trade: Create the trade client as context manager

        >>> from kraken.spot import Trade
        >>> with Trade(key="api-key", secret="secret-key") as trade:
        ...     print(trade.create_order(...))

    """

    def __init__(  # nosec: B107
        self: Trade,
        key: str = "",
        secret: str = "",
        url: str = "",
        proxy: str | None = None,
    ) -> None:
        super().__init__(key=key, secret=secret, url=url, proxy=proxy)
        self.__market: Market = Market()

    def __enter__(self: Self) -> Self:
        super().__enter__()
        return self

    @ensure_string("oflags")
    def create_order(  # pylint: disable=too-many-branches,too-many-arguments # noqa: PLR0913, PLR0917
        self: Trade,
        ordertype: str,
        side: str,
        pair: str,
        volume: str | float,
        price: str | float | None = None,
        price2: str | float | None = None,
        trigger: str | None = None,
        leverage: str | None = None,
        stptype: str | None = "cancel-newest",
        oflags: str | list[str] | None = None,
        timeinforce: str | None = None,
        displayvol: str | None = None,
        starttm: str | None = "0",
        expiretm: str | None = None,
        close_ordertype: str | None = None,
        close_price: str | float | None = None,
        close_price2: str | float | None = None,
        deadline: str | None = None,
        userref: int | None = None,
        cl_ord_id: str | None = None,
        *,
        truncate: bool = False,
        reduce_only: bool | None = False,
        validate: bool = False,
        extra_params: dict | None = None,
    ) -> dict:
        """
        Create a new order and place it on the market.

        Requires the ``Create and modify orders`` permission in the API key
        settings.

        If the traded asset is a tokenized asset, `extra_params` must contain
        the key `"asset_class"` with value `"tokenized_asset"`.

        - https://docs.kraken.com/api-reference/trading/add-order

        :param ordertype: The kind of the order, one of: ``market``, ``limit``,
            ``iceberg``, ``stop-loss``, ``take-profit``, ``stop-loss-limit``,
            ``take-profit-limit``, ``trailing-stop``, ``trailing-stop-limit``
            and ``settle-position`` (see:
            https://support.kraken.com/hc/en-us/sections/200577136-Order-types)
        :type ordertype: str
        :param side: ``buy`` or ``sell``
        :type side: str
        :param pair: The asset to trade
        :type pair: str
        :param volume: The volume of the position to create
        :type volume: str | float
        :param price: The limit price for ``limit`` and ``iceberg`` orders and
            the trigger price for orders with ``ordertype`` one of
            ``stop-loss``, ``stop-loss-limit``, ``take-profit``,
            ``take-profit-limit``, ``trailing-stop``, and
            ``trailing-stop-limit``
        :type price: str | float, optional
        :param price2: The limit price for ``stop-loss-limit``,
            ``take-profit-limit``, and ``trailing-stop-limit`` orders. The
            price2 can also be set to absolute or relative changes.
                * Prefixed using ``+`` or ``-`` defines the change in the quote
                  asset
                * Prefixed by ``#`` is the same as ``+`` or ``-`` but the sign
                  is set automatically
                * The percentage sign (``%``) can be used to define relative
                  changes.
        :type price2: str | float, optional
        :param trigger: What triggers the position of ``stop-loss``,
            ``stop-loss-limit``, ``take-profit``, ``take-profit-limit``,
            ``trailing-stop``, and ``trailing-stop-limit`` orders. Will also be
            used for associated conditional close orders. Kraken will use
            ``last`` if nothing is specified.
        :type trigger: str, optional
        :param leverage: The leverage
        :type leverage: str | float, optional
        :param stptype: Define what cancels the order, one of ``cancel-newest``,
            ``cancel-oldest``, ``cancel-both`` (default: ``cancel-newest``)
        :type stptype: str, optional
        :param oflags: Order flags like ``post``, ``fcib``, ``fciq``, ``viqc``
            (see the referenced Kraken documentation for more information)

            .. deprecated::
                Since 18 September 2025. Kraken accepts the ``nompp`` flag but
                ignores it: Market Price Protection can no longer be disabled.

        :type oflags: str | list[str], optional
        :param timeinforce: how long the order remains in the orderbook, one of:
            ``GTC``, ``IOC``, ``GTD``, ``FOK`` (see the referenced Kraken
            documentation
            for more information)
        :type timeinforce: str, optional
        :param displayvol: Define how much of the volume is visible in the
            orderbook (iceberg)
        :type displayvol: str | float, optional
        :param starttim: Unix timestamp or seconds defining the start time
            (default: ``"0"``)
        :type starttim: str, optional
        :param expiretm: Unix timestamp or time in seconds defining the
            expiration of the order, (default: ``"0"`` - i.e., no expiration)
        :type expiretm: str, optional
        :param close_ordertype: Conditional close order type, one of: ``limit``,
            ``iceberg``, ``stop-loss``, ``take-profit``, ``stop-loss-limit``,
            ``take-profit-limit``, ``trailing-stop``, ``trailing-stop-limit``
            (see the referenced Kraken documentation for more information)

            .. deprecated::
                Kraken decommissions conditional close orders, and with them
                ``close_ordertype``, ``close_price`` and ``close_price2``, on 1
                February 2027. Use the ``AddGroup`` endpoint through
                :func:`kraken.base_api.SpotClient.request` instead, see the
                `group orders guide
                <https://docs.kraken.com/exchange/guides/general/group-orders>`_.

        :type close_ordertype: str, optional
        :param close_price: Conditional close price (deprecated, see
            ``close_ordertype``)
        :type close_price: str | float, optional
        :param close_price2: The price2 for the conditional order - see the
            price2 parameter description (deprecated, see ``close_ordertype``)
        :type close_price2: str | float, optional
        :param deadline: RFC3339 timestamp + {0..60} seconds that defines when
            the matching engine should reject the order.
        :type deadline: str, optional
        :param truncate: If enabled: round the ``price`` and ``volume`` to
            Kraken's maximum allowed decimal places. See
            https://support.kraken.com/hc/en-us/articles/4521313131540 fore more
            information about decimals.
        :type truncate: bool, optional
        :param reduce_only: Reduce existing orders (default: ``False``)
        :type reduce_only: bool, optional
        :param validate: Validate the order without placing on the market
            (default: ``False``)
        :type validate: bool, optional
        :param userref: User reference id for example to group orders
        :type userref: int, optional
        :param cl_ord_id: Client order id, mutually exclusive with ``userref``
        :type cl_ord_id: str, optional
        :raises ValueError: If input is not correct
        :return: The transaction id
        :rtype: dict

        .. code-block:: python
            :linenos:
            :caption: Spot Trade: Create a market order

            >>> from kraken.spot import Trade
            >>> trade = Trade(key="api-key", secret="secret-key")
            >>> trade.create_order(
            ...     ordertype="market",
            ...     side="buy",
            ...     pair="XBTUSD",
            ...     volume="0.0001"
            ... )
            {
                'txid': ['TNGMNU-XQSRA-LKCWOK'],
                'descr': {
                    'order': 'buy 4.00000000 XBTUSD @ limit 23000.0'
                }
            }

        .. code-block:: python
            :linenos:
            :caption: Spot Trade: Create limit order

            >>> from kraken.spot import Trade
            >>> trade = Trade(key="api-key", secret="secret-key")
            >>> trade.create_order(
            ...     ordertype="limit",
            ...     side="buy",
            ...     pair="XBTUSD",
            ...     volume=4,
            ...     price=23000,
            ...     expiretm=121,
            ...     displayvol=0.5,
            ...     oflags=["post", "fcib"]
            ... )
            {
                'txid': ['TPPI2H-CUZZ2-EQR2IE'],
                'descr': {
                    'order': 'buy 4.0000 XBTUSD @ limit 23000.0'
                }
            }

        .. code-block:: python
            :linenos:
            :caption: Spot Trade: Create a stop loss order

            >>> from kraken.spot import Trade
            >>> trade = Trade(key="api-key", secret="secret-key")
            >>> trade.create_order(
            ...     ordertype="stop-loss",
            ...     pair="XBTUSD",
            ...     volume=20,
            ...     price=22000,
            ...     side="buy",
            ... )
            {
                'txid': ['THNUL1-8ZAS5-EEF3A8'],
                'descr': {
                    'order': 'buy 20.00000000 XBTUSD @ stop loss 22000.0'
                }
            }

        .. code-block:: python
            :linenos:
            :caption: Spot Trade: Create stop-loss-limit orders

            ''' When the price hits $24000, a limit buy order will be placed at
            $25000 with 4x leverage.
            '''

            >>> from kraken.spot import Trade
            >>> trade = Trade(key="api-key", secret="secret-key")
            >>> from datetime import datetime, timedelta, timezone
            >>> deadline = (
            ...     datetime.now(timezone.utc) + timedelta(seconds=20)
            ... ).isoformat()
            >>> trade.create_order(
            ...     ordertype="stop-loss-limit",
            ...     pair="XBTUSD",
            ...     side="buy",
            ...     volume=1.2,
            ...     price=24000,
            ...     price2=25000,
            ...     validate=True, # just validate the input, do not place on the market
            ...     trigger="last",
            ...     timeinforce="GTC",
            ...     leverage=4,
            ...     deadline=deadline,
            ... )
            {
                'descr': {
                    'order': 'buy 1.20000000 XBTUSD @ stop loss 24000.0 -> limit
                    25000.0 with 4:1 leverage'
                }
            }

            ''' The price2 can also be set to absolute or relative changes.
                * Prefixed using "+" or "-" defines the change in the quote
                  asset
                * Prefixed by # is the same as "+" and "-" but the sign is set
                  automatically
                * The the percentage sign "%" can be used to define relative
                  changes.
            '''
            >>> trade.create_order(
            ...     ordertype="stop-loss-limit",
            ...     pair="XBTUSD",
            ...     side="buy",
            ...     volume=1.2,
            ...     price=24000,
            ...     price2="+1000",
            ...     validate=True,
            ...     trigger="last",
            ...     timeinforce="GTC",
            ... )
            {
                'descr': {
                    'order': 'buy 1.20000000 XBTUSD @ stop loss 24000.0 -> limit
                    +1000.0'
                }
            }

        .. code-block:: python
            :linenos:
            :caption: Spot Trade: Attach a take-profit and a stop-loss with AddGroup

            >>> from kraken.spot import Trade
            >>> trade = Trade(key="api-key", secret="secret-key")
            >>> order = {"pair": "XBTUSD", "volume": "1"}
            >>> exit_order = order | {"type": "sell"}
            >>> trade.request(
            ...     method="POST",
            ...     uri="/0/private/AddGroup",
            ...     params={
            ...         "group_type": "bracket",
            ...         "primary_order": order
            ...         | {"type": "buy", "ordertype": "limit", "price": "50000"},
            ...         "orders": [
            ...             exit_order | {"ordertype": "take-profit", "price": "55000"},
            ...             exit_order | {"ordertype": "stop-loss", "price": "48500"},
            ...         ],
            ...     },
            ...     do_json=True,
            ... )
        """
        if any(
            defined(value) for value in (close_ordertype, close_price, close_price2)
        ):
            warnings.warn(
                _CONDITIONAL_CLOSE_DEPRECATION,
                category=DeprecationWarning,
                stacklevel=3,  # skip the ensure_string wrapper
            )
        params: dict = {
            "ordertype": ordertype,
            "type": side,
            "pair": pair,
            "volume": (
                volume
                if not truncate
                else self.truncate(
                    amount=volume,
                    amount_type="volume",
                    pair=pair,
                    asset_class=(
                        extra_params.get("asset_class", "currency")
                        if extra_params
                        else "currency"
                    ),
                )
            ),
            "stptype": stptype,
            "starttm": starttm,
            "validate": validate,
            "reduce_only": reduce_only,
        }

        trigger_ordertypes: tuple = (
            "stop-loss",
            "stop-loss-limit",
            "take-profit",
            "take-profit-limit",
            "trailing-stop",
            "trailing-stop-limit",
        )

        if defined(trigger):
            if ordertype not in trigger_ordertypes:
                raise ValueError(f"Cannot use trigger on ordertype {ordertype}!")
            params["trigger"] = trigger
        if defined(price):
            params["price"] = (
                price
                if not truncate
                else self.truncate(amount=price, amount_type="price", pair=pair)
            )
        if ordertype in {"stop-loss-limit", "take-profit-limit", "trailing-stop-limit"}:
            if not defined(price2):
                raise ValueError(
                    f"Ordertype {ordertype} requires a secondary price (price2)!",
                )
            params["price2"] = str(price2)
        elif price2 is not None:
            raise ValueError(
                f"Ordertype {ordertype} dos not allow a second price (price2)!",
            )
        params.update(
            {
                key: value
                for key, value in (
                    ("timeinforce", timeinforce),
                    ("oflags", oflags),
                    ("close[ordertype]", close_ordertype),
                    ("deadline", deadline),
                    ("userref", userref),
                    ("cl_ord_id", cl_ord_id),
                )
                if defined(value)
            },
        )
        params.update(
            {
                key: str(value)
                for key, value in (
                    ("expiretm", expiretm),
                    ("leverage", leverage),
                    ("close[price]", close_price),
                    ("close[price2]", close_price2),
                    ("displayvol", displayvol),
                )
                if defined(value)
            },
        )

        return self.request(  # type: ignore[return-value]
            method="POST",
            uri="/0/private/AddOrder",
            params=params,
            extra_params=extra_params,
        )

    def create_order_batch(
        self: Trade,
        orders: list[dict],
        pair: str,
        deadline: str | None = None,
        *,
        validate: bool = False,
        extra_params: dict | None = None,
    ) -> dict:
        """
        Create a batch of max 15 orders for a specific asset pair.

        Requires the ``Create and modify orders`` permission in
        the API key settings.

        - https://docs.kraken.com/api-reference/trading/add-order-batch

        :param orders: Dictionary of order objects (see the referenced Kraken documentation for more information)

            .. deprecated::
                Kraken decommissions the ``close`` object of an order on 1
                February 2027. Use the ``AddGroup`` endpoint through
                :func:`kraken.base_api.SpotClient.request` instead.

        :type orders: list[dict]
        :param pair: Asset pair to place the orders for
        :type pair: str
        :param deadline: RFC3339 timestamp + {0..60} seconds that defines when the matching engine should reject the order.
        :type deadline: str, optional
        :param validate: Validate the orders without placing them. (default: ``False``)
        :type validate: bool, optional
        :return: Information about the placed orders
        :rtype: dict

        .. code-block:: python
            :linenos:
            :caption: Spot Trade: Create a batch order

            >>> from kraken.spot import Trade
            >>> trade = Trade(key="api-key", secret="secret-key")
            >>> trade.create_order_batch(orders=[
            ...         {
            ...             "ordertype": "limit",
            ...             "price": 25000,
            ...             "timeinforce": "GTC",
            ...             "type": "buy",
            ...             "userref": 16861348843,
            ...             "volume": 1,
            ...         },
            ...         {
            ...             "ordertype": "limit",
            ...             "price": 1000000,
            ...             "timeinforce": "GTC",
            ...             "type": "sell",
            ...             "cl_ord_id": "my-client-order-id",
            ...             "volume": 2,
            ...         },
            ...     ],
            ...     pair="BTC/USD"
            ... )
            {
                'orders': [{
                    'order': 'buy 1 BTCUSD @ limit 25000',
                    'txid': 'O5TLGX-DKKTU-WKRAZ5'
                }, {
                    'order': "sell 2 BTCUSD @ limit 1000000',
                    'txid': 'OBGFYP-XVQNL-P4GMWF'
                }]
            }
        """
        if any("close" in order for order in orders):
            warnings.warn(
                _CONDITIONAL_CLOSE_DEPRECATION,
                category=DeprecationWarning,
                stacklevel=2,
            )
        params: dict = {"orders": orders, "pair": pair, "validate": validate}
        if defined(deadline):
            params["deadline"] = deadline
        return self.request(  # type: ignore[return-value]
            method="POST",
            uri="/0/private/AddOrderBatch",
            params=params,
            do_json=True,
            extra_params=extra_params,
        )

    def amend_order(  # pylint: disable=too-many-arguments # noqa: PLR0913, PLR0917
        self: Trade,
        txid: str | None = None,
        cl_ord_id: str | None = None,
        order_qty: str | float | None = None,
        display_qty: str | float | None = None,
        limit_price: str | float | None = None,
        trigger_price: str | float | None = None,
        pair: str | None = None,
        post_only: bool | None = None,  # noqa: FBT001
        deadline: str | None = None,
        *,
        extra_params: dict | None = None,
    ) -> dict:
        """
        Amend/modify an open order. The order to amend is identified by either
        ``txid`` or ``cl_ord_id``.

        Requires the ``Create and modify orders`` and ``Cancel & close orders``
        permissions in the API key settings.

        - https://docs.kraken.com/api-reference/trading/amend-order

        :param txid: The txid of the order to amend
        :type txid: str, optional
        :param cl_ord_id: Client order id of the order to amend
        :type cl_ord_id: str, optional
        :param order_qty: Set a new order quantity
        :type order_qty: str | float, optional
        :param display_qty: Set a new display quantity (iceberg orders only)
        :type display_qty: str | float, optional
        :param limit_price: Set a new limit price
        :type limit_price: str | float, optional
        :param trigger_price: Set a new trigger price
        :type trigger_price: str | float, optional
        :param pair: Required on amends for non-crypto pairs, i.e. provide the
            pair symbol for xstocks
        :type pair: str, optional
        :param post_only: Set the post-only flag (default: ``False``)
        :type post_only: bool, optional
        :param deadline: RFC3339 timestamp after which the matching engine
            rejects the request
        :type deadline: str, optional
        :return: Success or failure
        :rtype: dict

        .. code-block:: python
            :linenos:
            :caption: Spot Trade: Amend order

            >>> from kraken.spot import Trade
            >>> trade = Trade(key="api-key", secret="secret-key")
            >>> trade.amend_order(
            ...     txid="OVM3PT-56ACO-53SM2T",
            ...     limit_price="105636.9",
            ... )
        """
        params: dict = {
            key: value
            for key, value in (
                ("txid", txid),
                ("cl_ord_id", cl_ord_id),
                ("pair", pair),
                ("post_only", post_only),
                ("deadline", deadline),
            )
            if defined(value)
        }
        params.update(
            {
                key: str(value)
                for key, value in (
                    ("order_qty", order_qty),
                    ("display_qty", display_qty),
                    ("limit_price", limit_price),
                    ("trigger_price", trigger_price),
                )
                if defined(value)
            },
        )
        return self.request(  # type: ignore[return-value]
            "POST",
            uri="/0/private/AmendOrder",
            params=params,
            extra_params=extra_params,
        )

    @deprecated(
        "The 'edit_order' function uses Kraken's 'EditOrder' endpoint, which is"
        " decommissioned on 1 February 2027. Use 'amend_order' instead.",
    )
    @ensure_string("oflags")
    def edit_order(  # pylint: disable=too-many-arguments # noqa: PLR0913, PLR0917
        self: Trade,
        txid: str,
        pair: str,
        volume: str | float | None = None,
        price: str | float | None = None,
        price2: str | float | None = None,
        oflags: str | None = None,
        deadline: str | None = None,
        cancel_response: bool | None = None,  # noqa: FBT001
        userref: int | None = None,
        *,
        truncate: bool = False,
        validate: bool = False,
        extra_params: dict | None = None,
    ) -> dict:
        """
        .. deprecated::
            Kraken decommissions the ``EditOrder`` endpoint on 1 February 2027.
            Use :func:`kraken.spot.Trade.amend_order` instead, see `order amends
            <https://docs.kraken.com/exchange/guides/general/amends>`_ for how
            amends differ from edits.

        Edit an open order.

        Requires the ``Create and modify orders`` permission in the API key
        settings.

        - https://docs.kraken.com/api-reference/trading/edit-order

        :param txid: The txid of the order to edit
        :type txid: str
        :param pair: The asset pair of the order
        :type pair: str
        :param volume: Set a new volume
        :type volume: str | float, optional
        :param price: Set a new price
        :type price: str | float, optional
        :param price2: Set a new second price
        :type price2: str | float, optional
        :param oflags: Order flags like ``post``, ``fcib``, ``fciq``, ``viqc``
            (see the referenced Kraken documentation for more information)

            .. deprecated::
                Since 18 September 2025. Kraken accepts the ``nompp`` flag but
                ignores it: Market Price Protection can no longer be disabled.

        :type oflags: str | list[str], optional
        :param deadline: (see the referenced Kraken documentation for more information)
        :type deadline: string
        :param cancel_response: See the referenced Kraken documentation for more information
        :type cancel_response: bool, optional
        :param truncate: If enabled: round the ``price`` and ``volume`` to Kraken's
            maximum allowed decimal places. See https://support.kraken.com/hc/en-us/articles/4521313131540
            fore more information about decimals.
        :type truncate: bool, optional
        :param validate: Validate the order without placing on the market (default: ``False``)
        :type validate: bool, optional
        :param userref: User reference id for example to group orders
        :type userref: int
        :return: Success or failure
        :rtype: dict

        .. code-block:: python
            :linenos:
            :caption: Spot Trade: Modify an order

            >>> from kraken.spot import Trade
            >>> trade = Trade(key="api-key", secret="secret-key")
            >>> trade.edit_order(txid="OBGFYP-XVQNL-P4GMWF",
            ...     volume=0.75,
            ...     pair="XBTUSD",
            ...     price=1250000
            ... )
            {
                'status': 'ok',
                'txid': 'OFVXHJ-KPQ3B-VS7ELA',
                'originaltxid': 'OBGFYP-XVQNL-P4GMWF',
                'volume': '0.75',
                'price': '1250000',
                'orders_cancelled': 1,
                'descr': {
                    'order': 'sell 0.75 XXBTZUSD @ limit 1250000'
                }
            }
        """
        params: dict = {"txid": txid, "pair": pair, "validate": validate}
        if defined(userref):
            params["userref"] = userref
        if defined(volume):
            params["volume"] = (
                str(volume)
                if not truncate
                else self.truncate(amount=volume, amount_type="volume", pair=pair)
            )
        if defined(price):
            params["price"] = (
                str(price)
                if not truncate
                else self.truncate(amount=price, amount_type="price", pair=pair)
            )
        if defined(price2):
            params["price2"] = price2
        if defined(oflags):
            params["oflags"] = oflags
        if defined(cancel_response):
            params["cancel_response"] = cancel_response
        if defined(deadline):
            params["deadline"] = deadline
        return self.request(  # type: ignore[return-value]
            "POST",
            uri="/0/private/EditOrder",
            params=params,
            extra_params=extra_params,
        )

    def cancel_order(
        self: Trade,
        txid: str | int | None = None,
        cl_ord_id: str | None = None,
        *,
        extra_params: dict | None = None,
    ) -> dict:
        """
        Cancel a specific order by ``txid`` or ``cl_ord_id``. Instead of a
        transaction id a user reference id can be passed as ``txid``.

        Requires the ``Cancel/close orders`` permission in
        the API key settings.

        - https://docs.kraken.com/api-reference/trading/cancel-order

        :param txid: Transaction id or user reference id to cancel
        :type txid: str | int, optional
        :param cl_ord_id: Client order id to cancel
        :type cl_ord_id: str, optional
        :return: Success or failure - Number of closed orders
        :rtype: dict

        .. code-block:: python
            :linenos:
            :caption: Spot Trade: Cancel an order

            >>> from kraken.spot import Trade
            >>> trade = Trade(key="api-key", secret="secret-key")
            >>> trade.cancel_order(txid="OAUHYR-YCVK6-P22G6P")
            { 'count': 1 }
        """
        params: dict = {}
        if defined(txid):
            params["txid"] = txid
        if defined(cl_ord_id):
            params["cl_ord_id"] = cl_ord_id
        return self.request(  # type: ignore[return-value]
            method="POST",
            uri="/0/private/CancelOrder",
            params=params,
            extra_params=extra_params,
        )

    def cancel_all_orders(
        self: Trade,
        *,
        extra_params: dict | None = None,
    ) -> dict:
        """
        Cancel all open orders.

        Requires the ``Cancel/close orders`` permission in
        the API key settings.

        - https://docs.kraken.com/api-reference/trading/cancel-all-orders

        :return: Success or failure - Number of closed orders
        :rtype: dict

        .. code-block:: python
            :linenos:
            :caption: Spot Trade: Cancel all open orders

            >>> from kraken.spot import Trade
            >>> trade = Trade(key="api-key", secret="secret-key")
            >>> trade.cancel_all_orders()
            { 'count': 2 }
        """
        return self.request(  # type: ignore[return-value]
            method="POST",
            uri="/0/private/CancelAll",
            extra_params=extra_params,
        )

    def cancel_all_orders_after_x(
        self: Trade,
        timeout: int = 0,
        *,
        extra_params: dict | None = None,
    ) -> dict:
        """
        Cancel all orders after a timeout. This can be used as Dead Man's Switch.

        Requires the ``Create and modify orders`` permission in
        the API key settings.

        - https://docs.kraken.com/api-reference/trading/cancel-all-orders-after-x

        :param timeout: Optional The timeout in seconds, deactivate by passing the default: ``0``
        :type timeout: int, optional
        :return: Current time and trigger time
        :rtype: dict

        .. code-block:: python
            :linenos:
            :caption: Spot Trade: Set the Death Man's Switch

            >>> from kraken.spot import Trade
            >>> trade = Trade(key="api-key", secret="secret-key")
            >>> trade.cancel_all_orders_after_x(timeout=60)
            {
                'currentTime': '2023-04-06T06:51:56Z',
                'triggerTime': '2023-04-06T06:52:56Z'
            }
        """
        return self.request(  # type: ignore[return-value]
            method="POST",
            uri="/0/private/CancelAllOrdersAfter",
            params={"timeout": timeout},
            extra_params=extra_params,
        )

    def cancel_order_batch(
        self: Trade,
        orders: list[str | int],
        *,
        extra_params: dict | None = None,
    ) -> dict:
        """
        Cancel a a list of orders by ``txid`` or ``userref``

        Requires the ``Cancel/close orders`` permission in
        the API key settings.

        - https://docs.kraken.com/api-reference/trading/cancel-order-batch

        :param orders: List of orders to cancel
        :type orders: list[str | int]
        :return: Success or failure - Number of closed orders
        :rtype: dict

        .. code-block:: python
            :linenos:
            :caption: Spot Trade: Cancel multiple orders

            >>> from kraken.spot import Trade
            >>> trade = Trade(key="api-key", secret="secret-key")
            >>> trade.cancel_order_batch(
            ...     orders=["OG5IL4-6AR7I-ZAPZEZ", "OAUHYR-YCVK6-P22G6P"]
            ... )
            { count': 2 }
        """
        return self.request(  # type: ignore[return-value]
            method="POST",
            uri="/0/private/CancelOrderBatch",
            params={"orders": orders},
            do_json=True,
            extra_params=extra_params,
        )

    @lru_cache
    def truncate(
        self: Trade,
        amount: Decimal | float | str,
        amount_type: str,
        pair: str,
        asset_class: str = "currency",
    ) -> str:
        """
        Kraken only allows volume and price amounts to be specified with a
        specific number of decimal places, and these vary depending on the
        currency pair used.

        This function converts an amount of a specific type and pair to a string
        that uses the correct number of decimal places.

        This function uses caching. Run ``truncate.clear_cache()`` to clear.

        :param amount: The floating point number to represent
        :type amount: Decimal | float | str
        :param amount_type: What the amount represents. Either ``"price"`` or
            ``"volume"``
        :type amount_type: str
        :param pair: The currency pair the amount is in reference to.
        :type pair: str
        :param asset_class: The asset class of the base currency. Default is
            ``"currency"``. If the traded asset is a tokenized asset, set this
            to ``"tokenized_asset"``.
        :type asset_class: str, optional
        :raises ValueError: If the ``amount_type`` is ``price`` and the price is
            less than the costmin.
        :raises ValueError: If the ``amount_type`` is ``volume`` and the volume
            is less than the ordermin.
        :raises ValueError: If no valid ``amount_type`` was passed.
        :return: A string representation of the amount.
        :rtype: str

        .. code-block:: python
            :linenos:
            :caption: Spot Trade: Truncate

            >>> print(trade.truncate(
            ...     amount=0.123456789,
            ...     amount_type="volume",
            ...     pair="XBTUSD"
            ... ))
            0.12345678

            >>> print(trade.truncate(
            ...     amount=21123.12849829993,
            ...     amount_type="price",
            ...     pair="XBTUSD")
            ... ))
            21123.1

            >>> print(trade.truncate(
            ...     amount=0.1,
            ...     amount_type="volume",
            ...     pair="XBTUSD"
            ... ))
            0.10000000

            >>> print(trade.truncate(
            ...     amount=21123,
            ...     amount_type="price",
            ...     pair="XBTUSD"
            ... ))
            21123.0
        """
        if amount_type not in {"price", "volume"}:
            raise ValueError("Amount type must be 'volume' or 'price'!")

        pair_data: dict = self.__market.get_asset_pairs(
            pair=pair,
            aclass_base=asset_class,
        )
        data: dict = pair_data[next(iter(pair_data))]

        pair_decimals: int = int(data["pair_decimals"])
        lot_decimals: int = int(data["lot_decimals"])

        ordermin: Decimal = Decimal(data["ordermin"])
        costmin: Decimal = Decimal(data["costmin"])

        amount = Decimal(amount)
        decimals: int

        if amount_type == "price":
            if costmin > amount:
                raise ValueError(f"Price is less than the costmin: {costmin}!")
            decimals = pair_decimals
        else:  # amount_type == "volume":
            if ordermin > amount:
                raise ValueError(f"Volume is less than the ordermin: {ordermin}!")
            decimals = lot_decimals

        amount_rounded: float = floor(float(amount) * 10**decimals) / 10**decimals
        return f"{amount_rounded:.{decimals}f}"


__all__ = ["Trade"]
