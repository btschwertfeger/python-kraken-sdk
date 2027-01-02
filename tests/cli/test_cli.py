# -*- mode: python; coding: utf-8 -*-
#
# Copyright (C) 2024 Benjamin Thomas Schwertfeger
# All rights reserved.
# https://github.com/btschwertfeger
#
# SPDX-License-Identifier: Apache-2.0
#

"""Module implementing end-to-end tests for the command-line interface"""

from __future__ import annotations

from typing import TYPE_CHECKING

from kraken.cli import cli

if TYPE_CHECKING:
    from click.testing import CliRunner
import pytest


@pytest.mark.e2e
@pytest.mark.spot
def test_cli_version(cli_runner: CliRunner) -> None:
    result = cli_runner.invoke(cli, ["--version"], catch_exceptions=False)
    assert result.exit_code == 0


@pytest.mark.e2e
@pytest.mark.spot
@pytest.mark.parametrize(
    "args",
    [
        pytest.param(
            ["spot", "https://api.kraken.com/0/public/Time"],
            id="spot_public_full_url",
        ),
        pytest.param(
            ["spot", "/0/public/Time"],
            id="spot_public_path_only",
        ),
        pytest.param(
            ["spot", "-X", "GET", "/0/public/Time"],
            id="spot_public_X_path_only",
        ),
        pytest.param(
            ["spot", "https://api.kraken.com/0/public/Assets"],
            id="spot_public_assets",
        ),
        pytest.param(
            ["spot", "https://api.kraken.com/0/public/Assets?asset=XBT,ETH"],
            id="spot_public_assets_with_query",
        ),
        pytest.param(
            ["spot", "https://api.kraken.com/0/public/Ticker"],
            id="spot_public_ticker",
        ),
        pytest.param(
            ["spot", "https://api.kraken.com/0/public/OHLC?pair=XBTUSD&interval=1440"],
            id="spot_public_ohlc_with_multiple_params",
        ),
        pytest.param(
            ["spot", "https://api.kraken.com:443/0/public/Time"],
            id="spot_public_with_port",
        ),
    ],
)
def test_cli_spot_public(cli_runner: CliRunner, args: list[str]) -> None:
    result = cli_runner.invoke(cli, args)
    assert result.exit_code == 0


@pytest.mark.e2e
@pytest.mark.usefixtures("with_spot_secrets")
@pytest.mark.spot
@pytest.mark.spot_auth
@pytest.mark.parametrize(
    "args",
    [
        pytest.param(
            ["spot", "-X", "POST", "https://api.kraken.com/0/private/BalanceEx"],
            id="spot_private_balance_full_url",
        ),
        pytest.param(
            ["spot", "-X", "POST", "/0/private/BalanceEx"],
            id="spot_private_balance_path_only",
        ),
        pytest.param(
            [
                "spot",
                "-X",
                "POST",
                "https://api.kraken.com/0/private/TradeBalance",
                "-d",
                '{"asset": "DOT"}',
            ],
            id="spot_private_trade_balance_with_data_full_url",
        ),
        pytest.param(
            ["spot", "-X", "POST", "/0/private/TradeBalance", "-d", '{"asset": "DOT"}'],
            id="spot_private_trade_balance_with_data_path_only",
        ),
    ],
)
def test_cli_spot_private(cli_runner: CliRunner, args: list[str]) -> None:
    result = cli_runner.invoke(cli, args)
    assert result.exit_code == 0


@pytest.mark.e2e
@pytest.mark.futures
@pytest.mark.parametrize(
    "args",
    [
        pytest.param(
            ["futures", "https://futures.kraken.com/api/charts/v1/spot/PF_XBTUSD/1d"],
            id="futures_public_charts_full_url",
        ),
        pytest.param(
            ["futures", "/api/charts/v1/spot/PF_XBTUSD/1d"],
            id="futures_public_charts_path_only",
        ),
    ],
)
def test_cli_futures_public(cli_runner: CliRunner, args: list[str]) -> None:
    result = cli_runner.invoke(cli, args)
    assert result.exit_code == 0


@pytest.mark.e2e
@pytest.mark.usefixtures("with_futures_secrets")
@pytest.mark.futures
@pytest.mark.futures_auth
@pytest.mark.parametrize(
    "args",
    [
        pytest.param(
            ["futures", "https://futures.kraken.com/derivatives/api/v3/openpositions"],
            id="futures_public_openpositions_full_url",
        ),
        pytest.param(
            ["futures", "/derivatives/api/v3/openpositions"],
            id="futures_public_openpositions_path_only",
        ),
    ],
)
def test_cli_futures_private(cli_runner: CliRunner, args: list[str]) -> None:
    result = cli_runner.invoke(cli, args)
    assert result.exit_code == 0


@pytest.mark.unit
@pytest.mark.spot
@pytest.mark.parametrize(
    ("url", "expected"),
    [
        pytest.param(
            "https://api.kraken.com/0/public/Time",
            "https://api.kraken.com",
            id="standard_spot_url",
        ),
        pytest.param(
            "https://api.vip.uat.lobster.kraken.com/0/private/BalanceEx",
            "https://api.vip.uat.lobster.kraken.com",
            id="custom_kraken_instance",
        ),
        pytest.param(
            "http://localhost:8080/api/v1/endpoint",
            "http://localhost:8080",
            id="http_localhost",
        ),
        pytest.param(
            "https://futures.kraken.com/derivatives/api/v3/openpositions",
            "https://futures.kraken.com",
            id="futures_url",
        ),
        pytest.param(
            "https://demo-futures.kraken.com/api/v3/accounts",
            "https://demo-futures.kraken.com",
            id="demo_sandbox_url",
        ),
        pytest.param(
            "/0/public/Time",
            "",
            id="path_only_no_scheme",
        ),
        pytest.param(
            "api/v1/endpoint",
            "",
            id="relative_path",
        ),
        pytest.param(
            "",
            "",
            id="empty_string",
        ),
        pytest.param(
            "https://api.kraken.com:443/0/public/Time",
            "https://api.kraken.com:443",
            id="url_with_port",
        ),
        pytest.param(
            "https://api.kraken.com/0/public/Assets?asset=XBT,ETH",
            "https://api.kraken.com",
            id="url_with_query_params",
        ),
    ],
)
def test_get_base_url(url: str, expected: str) -> None:
    """Test the get_base_url function extracts base URLs correctly"""
    from kraken.cli import _get_base_url  # noqa: PLC2701,PLC0415

    assert _get_base_url(url) == expected


@pytest.mark.unit
@pytest.mark.spot
@pytest.mark.parametrize(
    ("url", "expected"),
    [
        pytest.param(
            "https://api.kraken.com/0/public/Time",
            "/0/public/Time",
            id="standard_spot_url",
        ),
        pytest.param(
            "https://api.vip.uat.lobster.kraken.com/0/private/BalanceEx",
            "/0/private/BalanceEx",
            id="custom_kraken_instance",
        ),
        pytest.param(
            "http://localhost:8080/0/private/Balance",
            "/0/private/Balance",
            id="http_localhost",
        ),
        pytest.param(
            "https://futures.kraken.com/derivatives/api/v3/openpositions",
            "/derivatives/api/v3/openpositions",
            id="futures_url",
        ),
        pytest.param(
            "https://demo-futures.kraken.com/api/v3/accounts",
            "/api/v3/accounts",
            id="demo_sandbox_url",
        ),
        pytest.param(
            "/0/public/Time",
            "/0/public/Time",
            id="path_only_no_scheme",
        ),
        pytest.param(
            "api/v1/endpoint",
            "api/v1/endpoint",
            id="relative_path",
        ),
        pytest.param(
            "",
            "",
            id="empty_string",
        ),
        pytest.param(
            "https://api.kraken.com:443/0/public/Time",
            "/0/public/Time",
            id="url_with_port",
        ),
        pytest.param(
            "https://api.kraken.com/0/public/Assets?asset=XBT,ETH",
            "/0/public/Assets?asset=XBT,ETH",
            id="url_with_query_params",
        ),
        pytest.param(
            "https://api.kraken.com/0/public/OHLC?pair=XBTUSD&interval=1440",
            "/0/public/OHLC?pair=XBTUSD&interval=1440",
            id="url_with_multiple_query_params",
        ),
        pytest.param(
            "https://futures.kraken.com/api/charts/v1/spot/PF_XBTUSD/1d",
            "/api/charts/v1/spot/PF_XBTUSD/1d",
            id="futures_charts_url",
        ),
        pytest.param(
            "/derivatives/api/v3/openpositions",
            "/derivatives/api/v3/openpositions",
            id="derivatives_path_only",
        ),
    ],
)
def test_get_uri_path(url: str, expected: str) -> None:
    """Test the _get_uri_path function extracts URI paths correctly"""
    from kraken.cli import _get_uri_path  # noqa: PLC2701,PLC0415

    assert _get_uri_path(url) == expected


@pytest.mark.unit
@pytest.mark.spot
@pytest.mark.futures
@pytest.mark.parametrize(
    ("args", "exit_code", "message"),
    [
        pytest.param(
            ["spot", "-d", "{", "/0/public/Assets"],
            1,
            "Could not parse the passed data.",
            id="spot_unparsable_data",
        ),
        pytest.param(
            ["futures", "-d", "{", "/api/v3/endpoint"],
            1,
            "Could not parse the passed data.",
            id="futures_unparsable_data",
        ),
        pytest.param(
            ["futures", "-q", "{", "/api/v3/endpoint"],
            1,
            "Could not parse the passed data.",
            id="futures_unparsable_query",
        ),
        pytest.param(
            ["spot", "/0/private/Balance"],
            1,
            "Missing credentials",
            id="spot_missing_credentials",
        ),
        pytest.param(
            ["futures", "/derivatives/api/v3/openpositions"],
            1,
            "Missing credentials",
            id="futures_missing_credentials",
        ),
        *(
            pytest.param(
                ["spot", uri],
                1,
                "Missing credentials",
                id=f"spot{uri.replace('/', '_')}_missing_credentials",
            )
            for uri in (
                "/affiliate/v1/payout-history",
                "/funding/v1/networks",
                "/transfer/v1/account-transfers",
            )
        ),
    ],
)
def test_cli_errors_before_request(
    cli_runner: CliRunner,
    caplog: pytest.LogCaptureFixture,
    args: list[str],
    exit_code: int,
    message: str,
) -> None:
    """Test how the CLI exits on errors raised before a request is sent"""
    env = dict.fromkeys(
        f"KRAKEN_{market}_{name}"
        for market in ("SPOT", "FUTURES")
        for name in ("API_KEY", "SECRET_KEY")
    )

    result = cli_runner.invoke(cli, args, env=env, catch_exceptions=False)

    assert result.exit_code == exit_code
    assert message in caplog.text
