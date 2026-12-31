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

from ..spot.conftest import spot_api_key, spot_secret_key

__all__ = ["spot_api_key", "spot_secret_key"]
