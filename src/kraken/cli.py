# -*- mode: python; coding: utf-8 -*-
#
# Copyright (C) 2023 Benjamin Thomas Schwertfeger
# https://github.com/btschwertfeger
#
# SPDX-License-Identifier: Apache-2.0
#
# pylint: disable=import-outside-toplevel

"""
Module implementing the command-line interface for the python-kraken-sdk.
"""

from __future__ import annotations

import logging
import sys
from json import JSONDecodeError, loads
from typing import TYPE_CHECKING, Any
from urllib.parse import urlparse

from click import echo
from cloup import (
    Choice,
    HelpFormatter,
    HelpTheme,
    Style,
    argument,
    group,
    option,
    pass_context,
)

if TYPE_CHECKING:
    from cloup import Context

LOG: logging.Logger = logging.getLogger(__name__)


def _print_version(
    ctx: Context,
    param: Any,  # noqa: ANN401, ARG001
    value: Any,  # noqa: ANN401
) -> None:
    """Prints the version of the package."""
    if not value or ctx.resilient_parsing:
        return
    from importlib.metadata import version  # noqa: PLC0415

    echo(version("python-kraken-sdk"))
    ctx.exit()


def _get_base_url(url: str) -> str:
    """Extracts the base URL from a full URL."""

    parsed_url = urlparse(url)
    if parsed_url.scheme and parsed_url.netloc:
        return f"{parsed_url.scheme}://{parsed_url.netloc}"
    return ""


def _get_uri_path(url: str) -> str:
    """
    Extracts the URI path from a full URL or returns the URL if it's already a
    path.
    """

    parsed_url = urlparse(url)
    if parsed_url.scheme and parsed_url.netloc:
        path = parsed_url.path
        if parsed_url.query:
            path += f"?{parsed_url.query}"
        return path
    return url


@group(
    context_settings={
        "auto_envvar_prefix": "KRAKEN",
        "help_option_names": ["-h", "--help"],
    },
    formatter_settings=HelpFormatter.settings(
        theme=HelpTheme(
            invoked_command=Style(fg="bright_yellow"),
            heading=Style(fg="bright_white", bold=True),
            constraint=Style(fg="magenta"),
            col1=Style(fg="bright_yellow"),
        ),
    ),
    no_args_is_help=True,
)
@option(
    "--version",
    is_flag=True,
    callback=_print_version,
    expose_value=False,
    is_eager=True,
)
@option(
    "-v",
    "--verbose",
    required=False,
    is_flag=True,
    help="Increase verbosity",
)
@pass_context
def cli(ctx: Context, **kwargs: dict) -> None:
    """Command-line tool to access the Kraken Crypto Asset Exchange API"""
    ctx.obj = kwargs

    logging.basicConfig(
        format="%(asctime)s %(levelname)8s | %(message)s",
        datefmt="%Y/%m/%d %H:%M:%S",
        level=logging.INFO if not kwargs["verbose"] else logging.DEBUG,
    )


@cli.command()
@option(
    "-X",
    required=True,
    type=Choice(["GET", "POST", "PUT", "DELETE"]),
    default="GET",
    help="Request method",
    show_default="GET",
)
@option(
    "-d",
    "--data",
    required=False,
    type=str,
    help="Payload as valid JSON string",
)
@option(
    "--timeout",
    required=False,
    type=int,
    default=10,
    help="Timeout in seconds",
)
@option(
    "--api-key",
    required=False,
    type=str,
    default="",
    help="Kraken Public API Key",
)
@option(
    "--secret-key",
    required=False,
    type=str,
    default="",
    help="Kraken Secret API Key",
)
@argument("url", type=str, required=True)
@pass_context
def spot(ctx: Context, url: str, **kwargs: dict) -> None:  # noqa: ARG001
    """Access the Kraken Spot REST API"""
    from kraken.base_api import (  # noqa: PLC0415
        SPOT_HEADER_NONCE_URI_PREFIXES,
        SpotClient,
    )

    client = SpotClient(
        key=kwargs["api_key"],  # type: ignore[arg-type]
        secret=kwargs["secret_key"],  # type: ignore[arg-type]
        url=_get_base_url(url),
    )

    uri = _get_uri_path(url)
    try:
        response = (
            client.request(  # pylint: disable=protected-access,no-value-for-parameter
                method=kwargs["x"],  # type: ignore[arg-type]
                uri=uri,
                params=loads(kwargs.get("data") or "{}"),  # type: ignore[arg-type]
                timeout=kwargs["timeout"],  # type: ignore[arg-type]
                auth="private" in uri.lower()
                or uri.startswith(SPOT_HEADER_NONCE_URI_PREFIXES),
            )
        )
    except JSONDecodeError as exc:
        LOG.error("Could not parse the passed data. %s", exc)
        sys.exit(1)
    except Exception as exc:  # noqa: BLE001
        LOG.error("Exception occurred: %s", exc)
        sys.exit(1)
    else:
        echo(response)
    sys.exit(0)


@cli.command()
@option(
    "-X",
    required=True,
    type=Choice(["GET", "POST", "PUT", "DELETE"]),
    default="GET",
    help="Request method",
    show_default="GET",
)
@option(
    "-d",
    "--data",
    required=False,
    type=str,
    help="POST parameters as valid JSON string",
)
@option(
    "-q",
    "--query",
    required=False,
    type=str,
    help="Query parameters as valid JSON string",
)
@option(
    "--timeout",
    required=False,
    type=int,
    default=10,
    help="Timeout in seconds",
)
@option(
    "--api-key",
    required=False,
    type=str,
    default="",
    help="Kraken Public API Key",
)
@option(
    "--secret-key",
    required=False,
    type=str,
    default="",
    help="Kraken Secret API Key",
)
@argument("url", type=str, required=True)
@pass_context
def futures(ctx: Context, url: str, **kwargs: dict) -> None:  # noqa: ARG001
    """Access the Kraken Futures REST API"""
    from kraken.base_api import FuturesClient  # noqa: PLC0415

    client = FuturesClient(
        key=kwargs["api_key"],  # type: ignore[arg-type]
        secret=kwargs["secret_key"],  # type: ignore[arg-type]
        url=_get_base_url(url),
    )

    uri = _get_uri_path(url)
    try:
        response = client.request(  # pylint: disable=protected-access,no-value-for-parameter
            method=kwargs["x"],  # type: ignore[arg-type]
            uri=uri,
            post_params=loads(kwargs.get("data") or "{}"),  # type: ignore[arg-type]
            query_params=loads(kwargs.get("query") or "{}"),  # type: ignore[arg-type]
            timeout=kwargs["timeout"],  # type: ignore[arg-type]
            auth="derivatives" in uri.lower(),
        )
    except JSONDecodeError as exc:
        LOG.error("Could not parse the passed data. %s", exc)
        sys.exit(1)
    except Exception as exc:  # noqa: BLE001
        LOG.error("Exception occurred: %s", exc)
        sys.exit(1)
    else:
        echo(response)
    sys.exit(0)
