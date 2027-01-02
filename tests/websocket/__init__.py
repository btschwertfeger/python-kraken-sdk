# -*- mode: python; coding: utf-8 -*-
#
# Copyright (C) 2026 Benjamin Thomas Schwertfeger
# https://github.com/btschwertfeger
#
# SPDX-License-Identifier: Apache-2.0
#

import pytest

# Keeps the values in the failure messages of the asserts in ``helper.py``.
pytest.register_assert_rewrite("tests.websocket.helper")
