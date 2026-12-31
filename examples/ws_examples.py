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
    key: str | None = os.getenv("SPOT_API_KEY")
    secret: str | None = os.getenv("SPOT_SECRET_KEY")

    clients: list[Client] = []
    try:
        client = Client()
        clients.append(client)
        await client.start()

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

        await asyncio.sleep(3)
        await client.unsubscribe(params=ticker)

        if key and secret:
            client_auth = Client(key=key, secret=secret, no_public=True)
            clients.append(client_auth)
            await client_auth.start()
            await client_auth.subscribe(
                params={"channel": "executions", "asset_class": "derivatives"},
            )
            # The account-wide channels "balances" and "ledgers" reject "asset_class".
            await client_auth.subscribe(params={"channel": "balances"})

        while not any(open_client.exception_occur for open_client in clients):
            await asyncio.sleep(6)
    finally:
        for open_client in clients:
            await open_client.close()


if __name__ == "__main__":
    asyncio.run(main())
