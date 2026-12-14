# -*- coding: utf-8 -*-
# Copyright (c) 2026, Barrio Farma and Contributors
# See license.txt

"""El estante que ve el cajero sigue al lote, no al saldo mezclado del producto."""

import unittest

from barriofarma_app.barriofarma_app.api.pos_shelf import (
	batch_filter_for_item,
	batch_qty_by_shelf,
)


class TestBatchShelfBalance(unittest.TestCase):
	def test_cenabast_stays_on_its_shelf_when_the_other_batch_is_sold(self):
		balances = batch_qty_by_shelf(
			[
				{"op": "in", "shelf": "Recepcion 1", "batch": "BF2128-CEN", "qty": 10},
				{"op": "in", "shelf": "Recepcion 1", "batch": "BF2128-SALA", "qty": 4},
				{
					"op": "move",
					"from_shelf": "Recepcion 1",
					"to_shelf": "SV1",
					"batch": "BF2128-CEN",
					"qty": 10,
				},
				{
					"op": "move",
					"from_shelf": "Recepcion 1",
					"to_shelf": "SV2",
					"batch": "BF2128-SALA",
					"qty": 4,
				},
				{"op": "out", "batch": "BF2128-SALA", "qty": 1},
			]
		)
		self.assertEqual(balances[("SV1", "BF2128-CEN")], 10)
		self.assertEqual(balances[("SV2", "BF2128-SALA")], 3)
		self.assertNotIn(("SV1", "BF2128-SALA"), balances)

	def test_item_without_batch_ignores_a_batch_filter(self):
		self.assertEqual(batch_filter_for_item(0, "BF2128-CEN"), "")
		self.assertEqual(batch_filter_for_item(1, "BF2128-CEN"), "BF2128-CEN")
