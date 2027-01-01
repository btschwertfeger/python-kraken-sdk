# !/usr/bin/env python3
# -*- mode: python; coding: utf-8 -*-
#
# Copyright (C) 2026 Benjamin Thomas Schwertfeger
# https://github.com/btschwertfeger
#
# SPDX-License-Identifier: Apache-2.0
#

"""
Module that provides an example usage for the client of Kraken's Unified
WebSocket.

At this point, Kraken's Unified WebSocket works for Derivatives, not yet for
Spot. Use ``kraken.spot.SpotWSClient`` for Spot.

https://docs.kraken.com/exchange/api-reference/unified-websocket
"""

from __future__ import annotations

import asyncio
import logging
import os

from kraken.websocket import WSClient

logging.basicConfig(
    format="%(asctime)s %(module)s,line: %(lineno)d %(levelname)8s | %(message)s",
    datefmt="%Y/%m/%d %H:%M:%S",
    level=logging.INFO,
)


class Client(WSClient):
    """Can be used to create a custom trading strategy"""

    async def on_message(self: Client, message: dict) -> None:
        """Receives the websocket messages"""
        if message.get("method") == "pong" or message.get("channel") == "heartbeat":
            return

        print(message)
        # … apply your trading strategy in this class
        # Authenticated clients can place orders:
        # await self.send_message(
        #     message={
        #         "method": "add_order",
        #         "params": {
        #             "asset_class": "derivatives",
        #             "order_type": "limit",
        #             "side": "buy",
        #             "order_qty": 1.0,
        #             "limit_price": 1234.5,
        #             "symbol": "PF_XBTUSD",
        #             "validate": True,
        #         },
        #     }
        # )


async def main() -> None:
    # The Unified WebSocket uses Spot API keys, also for Derivatives.
    key: str = os.getenv("SPOT_API_KEY", "")
    secret: str = os.getenv("SPOT_SECRET_KEY", "")

    # A client without keys, ``Client()``, also works for public channels such
    # as "ticker" and "book".
    async with Client(key=key, secret=secret) as client:
        ticker = {
            "channel": "ticker",
            "asset_class": "derivatives",
            "symbol": ["PF_XBTUSD"],
        }
        await client.subscribe(params=ticker)
        await client.subscribe(
            params={
                "channel": "book",
                "asset_class": "derivatives",
                "depth": 25,
                "symbol": ["PF_XBTUSD"],
            },
        )

        if key and secret:  # private channels need keys
            # Open orders and fills
            await client.subscribe(
                params={"channel": "executions", "asset_class": "derivatives"},
            )
            await client.subscribe(
                params={"channel": "positions", "asset_class": "derivatives"},
            )
            # The account-wide channels "balances" and "ledgers" reject "asset_class".
            await client.subscribe(params={"channel": "balances"})

        await asyncio.sleep(3)
        await client.unsubscribe(params=ticker)

        while not client.exception_occur:
            await asyncio.sleep(6)


if __name__ == "__main__":
    asyncio.run(main())
