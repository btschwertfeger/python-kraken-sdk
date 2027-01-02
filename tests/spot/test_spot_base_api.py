# -*- mode: python; coding: utf-8 -*-
#
# Copyright (C) 2023 Benjamin Thomas Schwertfeger
# All rights reserved.
# https://github.com/btschwertfeger
#
# SPDX-License-Identifier: Apache-2.0
#

"""Module that checks the general Spot Base API class as well as the Async Client."""

from __future__ import annotations

import random
import tempfile
from asyncio import run
from base64 import b64encode
from contextlib import suppress
from pathlib import Path
from time import sleep
from typing import TYPE_CHECKING
from unittest import IsolatedAsyncioTestCase

import pytest
from proxy import TestCase

from kraken.exceptions import (
    KrakenInvalidAPIKeyError,
    KrakenPermissionDeniedError,
    KrakenReferrerNotWhitelistedError,
)
from kraken.spot import SpotAsyncClient, SpotClient

if TYPE_CHECKING:
    from collections.abc import Callable

    from kraken.spot import Funding, Market, Trade, User
from typing import Any, Self

from .helper import is_not_error


@pytest.mark.integration
@pytest.mark.spot
class TestSpotBaseAPI:
    """Test class for Spot Base API functionality."""

    TEST_PAIR_XBTUSD = "XBTUSD"
    TEST_TXID = "OB6JJR-7NZ5P-N5SKCB"

    def test_KrakenSpotBaseAPI_without_exception(self: Self) -> None:
        """
        Checks first if the expected error will be raised and then creates a new
        KrakenSpotBaseAPI instance that does not raise the custom Kraken exceptions.
        This new instance then executes the same request and the returned response
        gets evaluated.
        """
        with pytest.raises(KrakenInvalidAPIKeyError):
            SpotClient(
                key="fake",
                secret="fake",
            ).request(method="POST", uri="/0/private/AddOrder", auth=True)

        assert SpotClient(
            key="fake",
            secret="fake",
            use_custom_exceptions=False,
        ).request(method="POST", uri="/0/private/AddOrder", auth=True).json() == {
            "error": ["EAPI:Invalid key"],
        }

    @pytest.mark.spot_auth
    def test_spot_rest_contextmanager(
        self: Self,
        spot_market: Market,
        spot_auth_funding: Funding,
        spot_auth_trade: Trade,
        spot_auth_user: User,
    ) -> None:
        """
        Checks if the clients can be used as context manager.
        """
        with spot_market as market:
            result = market.get_assets()
            assert is_not_error(result), result

        with spot_auth_funding as funding:
            assert isinstance(funding.get_deposit_methods(asset="XBT"), list)

        with spot_auth_user as user:
            assert is_not_error(user.get_account_balance())

        with spot_auth_trade as trade, pytest.raises(KrakenPermissionDeniedError):
            trade.cancel_order(txid=self.TEST_TXID)

    # ==============================================================================
    # Spot async client

    @pytest.mark.spot
    def test_spot_rest_async_client_get(self: Self) -> None:
        """
        Check the instantiation as well as a simple request using the async client.
        """

        async def check() -> None:
            client = SpotAsyncClient()
            try:
                assert is_not_error(
                    await client.request(
                        "GET",
                        "/0/public/OHLC",
                        params={"pair": "XBTUSD"},
                        auth=False,
                    ),
                )
            finally:
                await client.close()

        run(check())

    @pytest.mark.spot
    def test_spot_async_rest_contextmanager(
        self: Self,
        spot_api_key: str,
        spot_secret_key: str,
    ) -> None:
        """
        Checks if the clients can be used as context manager.
        """

        async def check() -> None:
            async with SpotAsyncClient(spot_api_key, spot_secret_key) as client:
                result = await client.request("GET", "/0/public/Time", auth=False)
                assert is_not_error(result), result

        run(check())

    @pytest.mark.spot
    @pytest.mark.spot_auth
    @pytest.mark.parametrize("report", ["trades", "ledgers"])
    def test_spot_rest_async_client_post_report(
        self: Self,
        report: str,
        spot_api_key: str,
        spot_secret_key: str,
    ) -> None:
        """
        Check the authenticated async client using multiple request to retrieve a
        the user-specific order report.
        """

        async def check() -> None:
            client = SpotAsyncClient(spot_api_key, spot_secret_key)

            try:
                export_descr = f"{report}-export-{random.randint(0, 10000)}"
                response = await client.request(
                    "POST",
                    "/0/private/AddExport",
                    params={
                        "report": report,
                        "description": export_descr,
                    },
                )
                assert is_not_error(response)
                assert "id" in response
                sleep(2)

                status = await client.request(
                    "POST",
                    "/0/private/ExportStatus",
                    params={"report": report},
                )
                assert isinstance(status, list)
                sleep(5)

                result = await client.request(
                    "POST",
                    "/0/private/RetrieveExport",
                    params={"id": response["id"]},
                    timeout=30,
                    return_raw=True,
                )

                with tempfile.TemporaryDirectory() as tmp_dir:
                    file_path = Path(tmp_dir) / f"{export_descr}.zip"

                    with file_path.open("wb") as file:
                        async for chunk in result.content.iter_chunked(1024):
                            file.write(chunk)

                status = await client.request(
                    "POST",
                    "/0/private/ExportStatus",
                    params={"report": report},
                )
                assert isinstance(status, list)
                for response in status:
                    if response.get("delete"):
                        # ignore already deleted reports
                        continue
                    assert "id" in response
                    with suppress(Exception):
                        assert isinstance(
                            await client.request(
                                "POST",
                                "/0/private/RemoveExport",
                                params={
                                    "id": response["id"],
                                    "type": "delete",
                                },
                            ),
                            dict,
                        )
                    sleep(2)
            finally:
                await client.close()

        run(check())


@pytest.fixture(params=[SpotClient, SpotAsyncClient])
def signed_request(
    request: pytest.FixtureRequest,
    spot_api_key: str,
    spot_secret_key: str,
) -> Callable[..., Any]:
    """
    Sends an authenticated request using the sync or async client. Tests don't
    take the credentials as arguments, since tracebacks would print them.
    """

    def send_request(method: str, uri: str, secret: str = "", **kwargs: Any) -> Any:
        if request.param is SpotClient:
            client = SpotClient(spot_api_key, secret or spot_secret_key)
            return client.request(method, uri, **kwargs)

        async def send() -> Any:
            async with SpotAsyncClient(
                spot_api_key,
                secret or spot_secret_key,
            ) as client:
                return await client.request(method, uri, **kwargs)

        return run(send())

    return send_request


@pytest.mark.integration
@pytest.mark.spot
@pytest.mark.spot_auth
class TestSpotHeaderNonceAPI:
    """
    Checks of the APIs that expect the nonce in a header, none of which changes
    anything. A 403 also passes, since keys like CI's lack the permissions but
    got signed correctly. A rejected signature is a 401.
    """

    @pytest.mark.parametrize(
        ("method", "uri", "params"),
        [
            pytest.param(
                "POST",
                "/transfer/v1/account-transfers",
                {
                    "from": {"account_id": "invalid"},
                    "to": {"account_id": "invalid"},
                    "amount": {
                        "asset_amount": {"asset": {"name": "INVALID"}, "amount": "0"},
                    },
                },
                id="transfer",
            ),
            # A query like account_id=invalid gets a 400 before the signature
            # is checked, so this one has none.
            pytest.param(
                "DELETE",
                "/funding/v1/addresses/00000000-0000-0000-0000-000000000000",
                None,
                id="delete_address",
            ),
        ],
    )
    def test_refused_write(
        self: Self,
        signed_request: Callable[..., Any],
        method: str,
        uri: str,
        params: dict | None,
    ) -> None:
        """Kraken refuses the content or the permissions, not the signature."""
        with pytest.raises(Exception, match=r"^(400|403|404) - "):
            signed_request(method, uri, params=params, do_json=True)

    def test_funding_get(self: Self, signed_request: Callable[..., Any]) -> None:
        """Kraken accepts the signature, including one over a rewritten query."""
        # Kraken ignores "extra". requests and aiohttp would re-quote the query.
        try:
            response = signed_request(
                "GET",
                "/funding/v1/methods/withdraw?asset[class]=currency&asset[name]=USDC&extra=a%3ab%2Cc",
                params={"limit": 1},
            )
        except Exception as exc:
            if not str(exc).startswith("403 - "):
                raise
        else:
            assert "methods" in response

    def test_affiliate_get_not_whitelisted(
        self: Self,
        signed_request: Callable[..., Any],
    ) -> None:
        """Keys of accounts that are no affiliate raise the custom exception."""
        try:
            signed_request("GET", "/affiliate/v1/payout-history")
        except KrakenReferrerNotWhitelistedError:
            pass  # expected with a permitted key of an account that is no affiliate
        except Exception as exc:
            # This type must not end up in the generic exception
            if not str(exc).startswith("403 - ") or "ReferrerNotWhitelisted" in str(
                exc,
            ):
                raise

    def test_other_error_stays_generic(
        self: Self,
        signed_request: Callable[..., Any],
    ) -> None:
        """Error types without an own exception raise ``Exception`` with the body."""
        with pytest.raises(Exception, match="Unauthenticated") as error:
            signed_request(
                "GET",
                "/funding/v1/networks",
                secret=b64encode(b"wrong secret").decode(),
            )
        assert type(error.value) is Exception


class TestProxyPyEmbedded(TestCase, IsolatedAsyncioTestCase):
    def get_proxy_str(self: Self) -> str:
        return f"http://127.0.0.1:{self.PROXY.flags.port}"

    @pytest.mark.integration
    @pytest.mark.spot
    @pytest.mark.spot_market
    def test_spot_rest_proxies(self: Self) -> None:
        """
        Checks if the clients can be used with a proxy.
        """
        client = SpotClient(proxy=self.get_proxy_str())
        assert is_not_error(
            client.request(
                "GET",
                "/0/public/OHLC",
                params={"pair": "XBTUSD"},
                auth=False,
            ),
        )

    @pytest.mark.integration
    @pytest.mark.spot
    @pytest.mark.spot_market
    @pytest.mark.asyncio
    async def test_spot_rest_proxies_async(self: Self) -> None:
        """
        Checks if the async clients can be used with a proxy.
        """
        client = SpotAsyncClient(proxy=self.get_proxy_str())
        res = await client.request(
            "GET",
            "/0/public/OHLC",
            params={"pair": "XBTUSD"},
            auth=False,
        )
        assert is_not_error(res)
