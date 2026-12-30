# -*- mode: python; coding: utf-8 -*-
#
# Copyright (C) 2023 Benjamin Thomas Schwertfeger
# All rights reserved.
# https://github.com/btschwertfeger
#
# SPDX-License-Identifier: Apache-2.0
#

"""Module that implements the unit and integration tests for the Spot user client."""

import random
import tempfile
from contextlib import suppress
from datetime import datetime
from pathlib import Path
from time import sleep
from typing import Self
from unittest import mock

import pytest

from kraken.exceptions import KrakenInvalidOrderError, KrakenPermissionDeniedError
from kraken.spot import User

from .helper import is_not_error


@pytest.mark.unit
@pytest.mark.spot
@pytest.mark.spot_user
class TestSpotUserUnit:
    """Offline unit tests for the Spot User client."""

    def test_get_balance(self: Self) -> None:
        """
        Checks the ``get_balance`` function by mocking the internal API call
        (``get_balances``, covered by the integration test) and checking the
        return value.
        """
        with mock.patch.object(
            User,
            "get_balances",
            return_value={
                "XXLM": {"balance": "0.00000000", "hold_trade": "0.00000000"},
                "ZEUR": {"balance": "500.0000", "hold_trade": "0.0000"},
                "XXBT": {"balance": "2.1031709100", "hold_trade": "0.1401000000"},
                "KFEE": {"balance": "7407.73", "hold_trade": "0.00"},
            },
        ):
            result: dict = User().get_balance(currency="XBT")
            assert result == {
                "currency": "XXBT",
                "balance": 2.1031709100,
                "available_balance": 1.96307091,
            }

    @pytest.mark.parametrize(
        ("fee_schedule", "expected"),
        [(True, "true"), (False, "false")],
    )
    def test_get_trade_volume_fee_schedule_serialization(
        self: Self,
        fee_schedule: bool,
        expected: str,
    ) -> None:
        """
        Checks that ``fee_schedule`` is sent as the lowercase JSON boolean
        literal Kraken expects, not Python's ``str(bool)`` capitalization
        (which Kraken rejects with ``EGeneral:Invalid arguments``).
        """
        with mock.patch.object(User, "request", return_value={}) as request:
            User().get_trade_volume(fee_schedule=fee_schedule)
            assert request.call_args.kwargs["params"]["fee_schedule"] == expected


@pytest.mark.unit
@pytest.mark.spot
@pytest.mark.spot_user
class TestSpotUserDeprecatedParameters:
    """Offline unit tests for the parameters Kraken deprecated."""

    @pytest.mark.parametrize(
        ("method", "kwargs"),
        [
            ("get_closed_orders", {"ofs": 1}),
            ("get_trades_history", {"ofs": 1}),
            ("get_trades_history", {"ledgers": False}),
            ("get_ledgers_info", {"ofs": 1}),
            ("get_ledgers_info", {"aclass": "currency"}),
            ("get_ledgers", {"id_": "id", "trades": False}),
        ],
    )
    def test_deprecated_parameter_warns_and_is_sent(
        self: Self,
        method: str,
        kwargs: dict,
    ) -> None:
        """Checks that passing the parameter warns and still sends it."""
        name, value = list(kwargs.items())[-1]
        with (
            mock.patch.object(User, "request", return_value={}) as request,
            pytest.warns(DeprecationWarning, match=name) as record,
        ):
            getattr(User(), method)(**kwargs)

        assert record[0].filename == __file__
        assert request.call_args.kwargs["params"][name] == value

    @pytest.mark.parametrize(
        ("method", "kwargs", "parameter"),
        [
            ("get_closed_orders", {}, "ofs"),
            ("get_trades_history", {}, "ofs"),
            ("get_trades_history", {}, "ledgers"),
            ("get_ledgers_info", {}, "ofs"),
            ("get_ledgers_info", {}, "aclass"),
            ("get_ledgers", {"id_": "id"}, "trades"),
        ],
    )
    def test_deprecated_parameter_is_not_sent_by_default(
        self: Self,
        method: str,
        kwargs: dict,
        parameter: str,
        recwarn: pytest.WarningsRecorder,
    ) -> None:
        """Checks that the default calls neither warn nor send the parameter."""
        with mock.patch.object(User, "request", return_value={}) as request:
            getattr(User(), method)(**kwargs)

        assert parameter not in request.call_args.kwargs["params"]
        assert not [w for w in recwarn if w.category is DeprecationWarning]


@pytest.mark.integration
@pytest.mark.spot
@pytest.mark.spot_auth
@pytest.mark.spot_user
class TestSpotUser:
    """Test class for Spot User client functionality."""

    TEST_TXID = "OXBBSK-EUGDR-TDNIEQ"
    TEST_USERREF = "1234567"
    TEST_ASSET_XBT = "XBT"
    TEST_ASSET_EUR = "EUR"
    TEST_ASSET_DOT = "DOT"

    def test_get_account_balance(self: Self, spot_auth_user: User) -> None:
        """
        Checks the ``get_account_balance`` function by validating that
        the response do not contain the error key.
        """
        assert is_not_error(spot_auth_user.get_account_balance())

    def test_get_balances(self: Self, spot_auth_user: User) -> None:
        """
        Checks the ``get_balances`` function by validating that
        the response do not contain the error key.
        """
        result: dict = spot_auth_user.get_balances()
        assert isinstance(result, dict)
        assert is_not_error(result)

    def test_get_trade_balance(self: Self, spot_auth_user: User) -> None:
        """
        Checks the ``get_trade_balances`` function by validating that
        the response do not contain the error key.

        (sleep since we don't want API rate limit error...)
        """
        sleep(3)
        assert is_not_error(spot_auth_user.get_trade_balance())
        assert is_not_error(spot_auth_user.get_trade_balance(asset="EUR"))

    def test_get_open_orders(self: Self, spot_auth_user: User) -> None:
        """
        Checks the ``get_open_orders`` function by validating that
        the response do not contain the error key.
        """
        assert is_not_error(spot_auth_user.get_open_orders(trades=True))
        assert is_not_error(
            spot_auth_user.get_open_orders(trades=False, userref="1234567"),
        )
        assert is_not_error(
            spot_auth_user.get_open_orders(
                trades=False,
                cl_ord_id="my-client-order-id",
            ),
        )

    def test_get_closed_orders(self: Self, spot_auth_user: User) -> None:
        """
        Checks the ``get_closed_orders`` function by validating that
        the responses do not contain the error key.
        """
        assert is_not_error(spot_auth_user.get_closed_orders())
        assert is_not_error(
            spot_auth_user.get_closed_orders(trades=True, userref="1234"),
        )
        assert is_not_error(
            spot_auth_user.get_closed_orders(
                trades=True,
                cl_ord_id="my-client-order-id",
            ),
        )
        assert is_not_error(
            spot_auth_user.get_closed_orders(trades=True, start="1668431675.4778206"),
        )
        assert is_not_error(
            spot_auth_user.get_closed_orders(
                trades=True,
                start="1668431675.4778206",
                end="1668455555.4778206",
                ofs=2,
            ),
        )
        assert is_not_error(
            spot_auth_user.get_closed_orders(
                trades=True,
                start="1668431675.4778206",
                end="1668455555.4778206",
                ofs=1,
                closetime="open",
            ),
        )

    def test_get_trades_info(self: Self, spot_auth_user: User) -> None:
        """
        Checks the ``get_trades_info`` function by validating that
        the responses do not contain the error key.
        """
        for params, method in zip(
            (
                {"txid": "OXBBSK-EUGDR-TDNIEQ"},
                {"txid": "OXBBSK-EUGDR-TDNIEQ", "trades": True},
                {"txid": "OQQYNL-FXCFA-FBFVD7"},
                {"txid": ["OE3B4A-NSIEQ-5L6HW3", "O23GOI-WZDVD-XWGC3R"]},
            ),
            (
                spot_auth_user.get_trades_info,
                spot_auth_user.get_trades_info,
                spot_auth_user.get_trades_info,
                spot_auth_user.get_trades_info,
            ),
            strict=True,
        ):
            try:
                assert is_not_error(method(**params))
            except KrakenInvalidOrderError:
                pass
            finally:
                sleep(2)

    def test_get_orders_info(self: Self, spot_auth_user: User) -> None:
        """
        Checks the ``get_orders_info`` function by validating that
        the responses do not contain the error key.
        """
        for params, method in zip(
            (
                {"txid": "OXBBSK-EUGDR-TDNIEQ"},
                {"txid": "OXBBSK-EUGDR-TDNIEQ", "trades": True},
                {"txid": "OQQYNL-FXCFA-FBFVD7", "consolidate_taker": True},
                {"txid": ["OE3B4A-NSIEQ-5L6HW3", "O23GOI-WZDVD-XWGC3R"]},
            ),
            (
                spot_auth_user.get_orders_info,
                spot_auth_user.get_orders_info,
                spot_auth_user.get_orders_info,
                spot_auth_user.get_orders_info,
            ),
            strict=True,
        ):
            try:
                assert is_not_error(method(**params))
            except KrakenInvalidOrderError:
                pass
            finally:
                sleep(2)

    def test_get_order_amends(self: Self, spot_auth_user: User) -> None:
        """
        Checks the ``get_order_amends`` function by validating that the responses do
        not contain the error key.
        """

        assert is_not_error(
            spot_auth_user.get_order_amends(order_id="OVM3PT-56ACO-53SM2T"),
        )

    def test_get_trades_history(self: Self, spot_auth_user: User) -> None:
        """
        Checks the ``get_trades_history`` function by validating that
        the responses do not contain the error key.
        """
        sleep(3)
        assert is_not_error(spot_auth_user.get_trades_history(type_="all", trades=True))
        assert is_not_error(
            spot_auth_user.get_trades_history(
                type_="closed position",
                start="1677717104",
                end="1677817104",
                ofs="1",
            ),
        )

    def test_get_open_positions(self: Self, spot_auth_user: User) -> None:
        """
        Checks the ``get_open_positions`` function by validating that
        the responses do not contain the error key.
        """
        assert isinstance(spot_auth_user.get_open_positions(), list)
        assert isinstance(
            spot_auth_user.get_open_positions(txid="OQQYNL-FXCFA-FBFVD7"),
            list,
        )
        assert isinstance(
            spot_auth_user.get_open_positions(txid="OQQYNL-FXCFA-FBFVD7", docalcs=True),
            list,
        )

    def test_get_ledgers_info(self: Self, spot_auth_user: User) -> None:
        """
        Checks the ``get_ledgers_info`` function by validating that
        the responses do not contain the error key.
        """
        assert is_not_error(spot_auth_user.get_ledgers_info())
        assert is_not_error(spot_auth_user.get_ledgers_info(type_="deposit"))
        assert is_not_error(
            spot_auth_user.get_ledgers_info(
                asset="EUR",
                start="1668431675.4778206",
                end="1668455555.4778206",
                ofs=2,
            ),
        )
        assert is_not_error(
            spot_auth_user.get_ledgers_info(
                asset=["EUR", "USD"],
            ),
        )
        assert is_not_error(
            spot_auth_user.get_ledgers_info(
                asset="EUR,USD",
            ),
        )

    def test_get_ledgers(self: Self, spot_auth_user: User) -> None:
        """
        Checks the ``get_ledgers`` function by validating that
        the responses do not contain the error key.
        """
        assert is_not_error(spot_auth_user.get_ledgers(id_="LNYQGU-SUR5U-UXTOWM"))
        assert is_not_error(
            spot_auth_user.get_ledgers(
                id_=["LNYQGU-SUR5U-UXTOWM", "LTCMN2-5DZHX-6CPRC4"],
                trades=True,
            ),
        )

    def test_get_trade_volume(self: Self, spot_auth_user: User) -> None:
        """
        Checks the ``get_trade_volume`` function by validating that
        the responses do not contain the error key.
        """
        assert is_not_error(spot_auth_user.get_trade_volume())
        assert is_not_error(spot_auth_user.get_trade_volume(pair="DOT/EUR"))

    def test_get_trade_volume_fee_schedule(self: Self, spot_auth_user: User) -> None:
        """
        Checks that ``fee_schedule=True`` includes the ``schedules`` field
        in the response, replacing the deprecated ``fees``/``fees_maker``
        fields on ``Market.get_asset_pairs``.
        """
        response = spot_auth_user.get_trade_volume(pair="XBTUSD", fee_schedule=True)
        assert is_not_error(response)
        assert "schedules" in response
        assert response["schedules"][0]["tiers"][0]["maker_fee"]

    @pytest.mark.parametrize("report", ["trades", "ledgers"])
    def test_request_save_export_report(
        self: Self,
        report: str,
        spot_auth_user: User,
    ) -> None:
        """
        Checks the ``save_export_report`` function by requesting an
        report and saving them.
        """
        with pytest.raises(
            ValueError,
            match=r"`report` must be either \"trades\" or \"ledgers\"",
        ):
            spot_auth_user.request_export_report(
                report="invalid",
                description="this is an invalid report type",
            )

        first_of_current_month = int(datetime.now().replace(day=1).timestamp())
        export_descr = f"{report}-export-{random.randint(0, 10000)}"
        response = spot_auth_user.request_export_report(
            report=report,
            description=export_descr,
            fields="all",
            format_="CSV",
            starttm=first_of_current_month,
            endtm=first_of_current_month + 100 * 100,
        )
        assert is_not_error(response)
        assert "id" in response
        sleep(2)

        status = spot_auth_user.get_export_report_status(report=report)
        assert isinstance(status, list)
        sleep(5)

        result = spot_auth_user.retrieve_export(id_=response["id"], timeout=30)

        with tempfile.TemporaryDirectory() as tmp_dir:
            file_path: Path = Path(tmp_dir) / f"{export_descr}.zip"

            with file_path.open("wb") as file:
                for chunk in result.iter_content(chunk_size=512):
                    if chunk:
                        file.write(chunk)

        status = spot_auth_user.get_export_report_status(report=report)
        assert isinstance(status, list)
        for response in status:
            if response.get("delete"):
                # ignore already deleted reports
                continue
            assert "id" in response
            with suppress(Exception):
                assert isinstance(
                    spot_auth_user.delete_export_report(
                        id_=response["id"],
                        type_="delete",
                    ),
                    dict,
                )
            sleep(2)

    def test_export_report_status_invalid(self: Self, spot_auth_user: User) -> None:
        """
        Checks the ``export_report_status`` function by passing an invalid
        report type.
        """
        with pytest.raises(
            ValueError,
            match=r"report must be one of \"trades\", \"ledgers\"",
        ):
            spot_auth_user.get_export_report_status(report="invalid")

    def test_create_subaccount_failing(self: Self, spot_auth_user: User) -> None:
        """
        Checks the ``create_subaccount`` function by creating one.

        Creating subaccounts is only available for institutional clients
        (July 2023), so a KrakenException.KrakenPermissionDeniedError will be
        raised.

        todo: test this using a valid account
        """
        with pytest.raises(KrakenPermissionDeniedError):
            spot_auth_user.create_subaccount(email="abc@welt.de", username="tomtucker")

    @pytest.mark.skip("Subaccount actions are only available for institutional clients")
    def test_account_transfer_failing(self: Self, spot_auth_user: User) -> None:
        """
        Checks the ``account_transfer`` function by creating one.

        Transferring funds between subaccounts is only available for institutional
        clients (July 2023), so a KrakenException.KrakenPermissionDeniedError will
        be raised.

        todo: test this using a valid account
        """
        spot_auth_user.account_transfer(
            asset="XBT",
            amount=1.0,
            from_="ABCD 1234 EFGH 5678",
            to_="JKIL 9012 MNOP 3456",
        )
