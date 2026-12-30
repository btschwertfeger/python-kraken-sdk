# -*- mode: python; coding: utf-8 -*-
#
# Copyright (C) 2023 Benjamin Thomas Schwertfeger
# All rights reserved.
# https://github.com/btschwertfeger
#
# SPDX-License-Identifier: Apache-2.0
#

"""Module that implements the integration tests for the Futures funding client."""

from typing import Self
from unittest import mock

import pytest

from kraken.futures import Funding

from .helper import is_success


@pytest.mark.integration
@pytest.mark.futures
@pytest.mark.futures_auth
@pytest.mark.futures_funding
class TestFuturesFunding:
    def test_get_historical_funding_rates(
        self: Self,
        futures_auth_funding: Funding,
    ) -> None:
        """
        Checks the ``get_historical_funding_rates`` function.
        """
        assert is_success(
            futures_auth_funding.get_historical_funding_rates(symbol="PF_XBTUSD"),
        )

    @pytest.mark.skip(reason="Tests do not have withdraw permission")
    def test_initiate_wallet_transfer(
        self: Self,
        futures_auth_funding: Funding,
    ) -> None:
        """
        Checks the ``initiate_wallet_transfer`` function - skipped since
        a transfer in testing is not desired.
        """
        raise NotImplementedError
        # accounts must exist..
        # print(futures_demo_funding.initiate_wallet_transfer(
        #     amount=200, fromAccount='Futures Wallet', toAccount='Spot Wallet', unit='XBT'
        # ))

    @pytest.mark.skip(reason="Tests do not have withdraw permission")
    def test_initiate_subccount_transfer(
        self: Self,
        futures_auth_funding: Funding,
    ) -> None:
        """
        Checks the ``initiate_subaccount_transfer`` function.
        """
        raise NotImplementedError
        # print(futures_demo_funding.initiate_subaccount_transfer(
        #     amount=200,
        #     fromAccount='The wallet (cash or margin account) from which funds should be debited',
        #     fromUser='The user account (this or a sub account) from which funds should be debited',
        #     toAccount='The wallet (cash or margin account) to which funds should be credited',
        #     toUser='The user account (this or a sub account) to which funds should be credited',
        #     unit='XBT',
        # ))

    @pytest.mark.skip(reason="Tests do not have withdraw permission")
    def test_initiate_withdrawal_to_spot_wallet(
        self: Self,
        futures_auth_funding: Funding,
    ) -> None:
        """
        Checks the ``initiate_withdrawal_to_spot_wallet`` function.
        """
        raise NotImplementedError
        # print(futures_demo_funding.initiate_withdrawal_to_spot_wallet(
        #     amount=200,
        #     currency='XBT',
        # ))


@pytest.mark.unit
@pytest.mark.futures
@pytest.mark.futures_funding
class TestFuturesFundingUnit:
    """Offline unit tests for the Futures Funding client."""

    def test_initiate_withdrawal_to_spot_wallet_is_deprecated(self: Self) -> None:
        """Checks that the method warns and still calls ``/withdrawal``."""
        with (
            mock.patch.object(Funding, "request", return_value={}) as request,
            pytest.warns(
                DeprecationWarning,
                match="initiate_wallet_transfer",
            ) as record,
        ):
            Funding().initiate_withdrawal_to_spot_wallet(amount=1, currency="XBT")

        assert record[0].filename == __file__
        assert request.call_args.kwargs["uri"] == "/derivatives/api/v3/withdrawal"
