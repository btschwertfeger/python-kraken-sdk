.. -*- mode: rst; coding: utf-8 -*-
..
.. Copyright (C) 2023 Benjamin Thomas Schwertfeger
.. https://github.com/btschwertfeger
..
.. SPDX-License-Identifier: Apache-2.0
..

.. _section-spot-rest-clients:

Spot REST Clients
==================

The :func:`kraken.base_api.SpotClient.request` method reaches every endpoint and
parameter of the Spot REST API. Look them up in Kraken's
`API documentation <https://docs.kraken.com/api/>`__ or the
`Spot REST OpenAPI specification <https://docs.kraken.com/openapi/spot-rest.yaml>`__.

The named clients (``User``, ``Market``, ``Trade``, ``Funding``, ``Earn``) are
kept for backward compatibility. They receive bug fixes and Kraken-driven
deprecations only.

.. autoclass:: kraken.base_api.SpotClient
   :members:
   :show-inheritance:
   :inherited-members:

.. autoclass:: kraken.base_api.SpotAsyncClient
   :members:
   :show-inheritance:
   :inherited-members:

.. autoclass:: kraken.spot.User
   :members:
   :show-inheritance:
   :inherited-members:

.. autoclass:: kraken.spot.Market
   :members:
   :show-inheritance:
   :inherited-members:

.. autoclass:: kraken.spot.Trade
   :members:
   :show-inheritance:
   :inherited-members:

.. autoclass:: kraken.spot.Funding
   :members:
   :show-inheritance:
   :inherited-members:

.. autoclass:: kraken.spot.Earn
   :members:
   :show-inheritance:
   :inherited-members:
