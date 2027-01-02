# -*- mode: python; coding: utf-8 -*-
#
# Copyright (C) 2026 Benjamin Thomas Schwertfeger
# https://github.com/btschwertfeger
#
# SPDX-License-Identifier: Apache-2.0
#

"""
Module providing fixtures used for the tests of Kraken's Unified WebSocket,
which authenticates with Spot API keys.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from ..spot.conftest import spot_api_key, spot_secret_key
from .helper import Client

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

__all__ = ["spot_api_key", "spot_secret_key"]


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
