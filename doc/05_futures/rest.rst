.. -*- mode: rst; coding: utf-8 -*-
..
.. Copyright (C) 2023 Benjamin Thomas Schwertfeger
.. https://github.com/btschwertfeger
..
.. SPDX-License-Identifier: Apache-2.0
..

.. _section-futures-rest-clients:

Futures REST Clients
====================

The :func:`kraken.base_api.FuturesClient.request` method reaches every endpoint
and parameter of the Futures REST API. Look them up in Kraken's
`API documentation <https://docs.kraken.com/api/>`__ or the
`Futures REST OpenAPI specification <https://docs.kraken.com/openapi/futures-rest.yaml>`__.

The named clients (``User``, ``Market``, ``Trade``, ``Funding``) are kept for
backward compatibility. They receive bug fixes and Kraken-driven deprecations
only.

.. autoclass:: kraken.base_api.FuturesClient
   :members:
   :show-inheritance:
   :inherited-members:

.. autoclass:: kraken.base_api.FuturesAsyncClient
   :members:
   :show-inheritance:
   :inherited-members:

.. autoclass:: kraken.futures.User
   :members:
   :show-inheritance:
   :inherited-members:

.. autoclass:: kraken.futures.Market
   :members:
   :show-inheritance:
   :inherited-members:

.. autoclass:: kraken.futures.Trade
   :members:
   :show-inheritance:
   :inherited-members:

.. autoclass:: kraken.futures.Funding
   :members:
   :show-inheritance:
   :inherited-members:
