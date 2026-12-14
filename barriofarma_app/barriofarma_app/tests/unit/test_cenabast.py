# -*- coding: utf-8 -*-
# Copyright (c) 2026, Barrio Farma and Contributors
# See license.txt

"""Reglas de origen y precio fijo Cenabast. La unidad de control es el lote."""

import unittest

import frappe

from barriofarma_app.barriofarma_app.utils.domain.cenabast import (
	CENABAST_COMPRA,
	CENABAST_SUPPLIER,
	CENABAST_VENTA,
	CenabastRuleError,
	enforce_purchase_rates,
	enforce_sale_rates,
	is_cenabast_supplier,
	receive_cenabast_balance,
	sell_cenabast_balance,
	merge_cenabast_balance,
	plan_batch_supplier_stamps,
	prefer_bundle_qty,
	receipt_lines_for_stamp,
	quote_pos_line_rate,
	select_item_price,
	split_origin_qty,
)


class _Doc:
	"""El padre no usa frappe._dict: ese tipo trae el metodo items y pisa el campo."""

	def __init__(self, **kwargs):
		self.__dict__.update(kwargs)

	def get(self, key, default=None):
		return self.__dict__.get(key, default)


class _Child:
	"""Imita PurchaseOrderItem: get y atributos, sin asignacion por indice."""

	def __init__(self, **kwargs):
		self.__dict__.update(kwargs)

	def get(self, key, default=None):
		return self.__dict__.get(key, default)

	def __setitem__(self, key, value):
		raise TypeError("item assignment")


def _row(item_code, rate=1000, batch_no=None, discount_percentage=0):
	return frappe._dict(
		item_code=item_code,
		rate=rate,
		price_list_rate=rate,
		batch_no=batch_no,
		discount_percentage=discount_percentage,
		discount_amount=0,
		serial_and_batch_bundle=None,
	)


class TestCenabastOrigin(unittest.TestCase):
	def test_supplier_match_is_exact(self):
		self.assertTrue(is_cenabast_supplier("Cenabast"))
		self.assertFalse(is_cenabast_supplier("Cenabast Sur"))
		self.assertFalse(is_cenabast_supplier(""))

	def test_on_hand_separates_cenabast_from_other_origin(self):
		cenabast_qty, total = split_origin_qty(
			[(CENABAST_SUPPLIER, 10), ("Laboratorio", 4), ("", 2)]
		)
		self.assertEqual(cenabast_qty, 10)
		self.assertEqual(total, 16)

	def test_empty_supplier_is_not_cenabast(self):
		cenabast_qty, total = split_origin_qty([("", 5)])
		self.assertEqual(cenabast_qty, 0)
		self.assertEqual(total, 5)

	def test_balance_merges_received_and_on_hand(self):
		rows = merge_cenabast_balance(
			[{"item_code": "BF-1", "warehouse": "Sala", "batch_no": "L1", "qty": 10}],
			[{"item_code": "BF-1", "warehouse": "Sala", "batch_no": "L1", "qty": 6}],
			[{"item_code": "BF-1", "batch_no": "L1"}],
		)
		self.assertEqual(len(rows), 1)
		self.assertEqual(rows[0]["received_qty"], 10)
		self.assertEqual(rows[0]["on_hand_qty"], 6)

	def test_bundle_qty_replaces_same_ledger_key(self):
		merged = prefer_bundle_qty(
			[{"item_code": "BF-1", "warehouse": "Sala", "batch_no": "L1", "qty": 6}],
			[{"item_code": "BF-1", "warehouse": "Sala", "batch_no": "L1", "qty": 6}],
		)
		self.assertEqual(len(merged), 1)
		self.assertEqual(merged[0]["qty"], 6)

	def test_stamp_sets_empty_supplier_and_refuses_another_origin(self):
		to_set = plan_batch_supplier_stamps([("BF-1", ["L1"])], {"L1": None})
		self.assertEqual(to_set, ["L1"])
		with self.assertRaises(CenabastRuleError) as ctx:
			plan_batch_supplier_stamps([("BF-1", ["L2"])], {"L2": "Laboratorio"})
		self.assertIn("Laboratorio", str(ctx.exception))
		self.assertIn("No se reasigna", str(ctx.exception))

	def test_stamp_requires_a_batch(self):
		with self.assertRaises(CenabastRuleError) as ctx:
			plan_batch_supplier_stamps([("BF-1", [])], {})
		self.assertIn("no tiene lote", str(ctx.exception))

	def test_other_supplier_is_not_stamped(self):
		doc = _Doc(supplier="Laboratorio", is_return=0, items=[_row("BF-1", batch_no="L1")])
		self.assertEqual(
			receipt_lines_for_stamp(doc, lambda row: [row.batch_no], lambda _code: True),
			[],
		)


class TestCenabastPrice(unittest.TestCase):
	def test_price_prefers_the_supplier_row(self):
		rate = select_item_price(
			[
				{"supplier": None, "price_list_rate": 100},
				{"supplier": CENABAST_SUPPLIER, "price_list_rate": 80},
			],
			supplier=CENABAST_SUPPLIER,
		)
		self.assertEqual(rate, 80)

	def test_purchase_uses_cenabast_compra(self):
		doc = _Doc(
			supplier=CENABAST_SUPPLIER,
			is_return=0,
			buying_price_list="Standard Buying",
			items=[_row("BF-1", rate=1500)],
		)
		changed = enforce_purchase_rates(
			doc,
			item_eligible=lambda _code: True,
			list_exists=True,
			rate_for_item=lambda _code: 990,
		)
		self.assertTrue(changed)
		self.assertEqual(doc.buying_price_list, CENABAST_COMPRA)
		self.assertEqual(doc.items[0].rate, 990)
		self.assertEqual(doc.items[0].price_list_rate, 990)

	def test_purchase_line_is_a_child_doc_not_a_dict(self):
		row = _Child(
			item_code="BF-0043",
			rate=150,
			price_list_rate=504,
			discount_percentage=0,
			discount_amount=354,
			batch_no=None,
		)
		doc = _Doc(
			supplier=CENABAST_SUPPLIER,
			is_return=0,
			buying_price_list=CENABAST_COMPRA,
			items=[row],
		)
		enforce_purchase_rates(
			doc,
			item_eligible=lambda _code: True,
			list_exists=True,
			rate_for_item=lambda _code: 150,
		)
		self.assertEqual(row.rate, 150)
		self.assertEqual(row.price_list_rate, 150)
		self.assertEqual(row.discount_amount, 0)

	def test_purchase_clears_the_gap_erpnext_stores_as_discount(self):
		"""PUR-ORD-2026-00006: rate Cenabast 450 y price_list_rate 1260 dejan discount_amount 810."""
		row = _row("BF-1224", rate=450)
		row.price_list_rate = 1260
		row.discount_amount = 810
		doc = _Doc(
			supplier=CENABAST_SUPPLIER,
			is_return=0,
			buying_price_list=CENABAST_COMPRA,
			items=[row],
		)
		enforce_purchase_rates(
			doc,
			item_eligible=lambda _code: True,
			list_exists=True,
			rate_for_item=lambda _code: 450,
		)
		self.assertEqual(row.rate, 450)
		self.assertEqual(row.price_list_rate, 450)
		self.assertEqual(row.discount_amount, 0)

	def test_purchase_blocks_when_the_list_or_the_price_is_missing(self):
		doc = _Doc(
			supplier=CENABAST_SUPPLIER,
			is_return=0,
			buying_price_list=None,
			items=[_row("BF-1")],
		)
		with self.assertRaises(CenabastRuleError) as missing_list:
			enforce_purchase_rates(
				doc,
				item_eligible=lambda _code: True,
				list_exists=False,
				rate_for_item=lambda _code: None,
			)
		self.assertIn(CENABAST_COMPRA, str(missing_list.exception))
		with self.assertRaises(CenabastRuleError) as missing_price:
			enforce_purchase_rates(
				doc,
				item_eligible=lambda _code: True,
				list_exists=True,
				rate_for_item=lambda _code: None,
			)
		self.assertIn("BF-1", str(missing_price.exception))
		self.assertIn(CENABAST_COMPRA, str(missing_price.exception))

	def test_purchase_rejects_an_item_that_is_not_eligible(self):
		doc = _Doc(
			supplier=CENABAST_SUPPLIER,
			is_return=0,
			buying_price_list=None,
			items=[_row("BF-2302")],
		)
		with self.assertRaises(CenabastRuleError) as ctx:
			enforce_purchase_rates(
				doc,
				item_eligible=lambda _code: False,
				list_exists=True,
				rate_for_item=lambda _code: 10,
			)
		self.assertIn("BF-2302", str(ctx.exception))
		self.assertIn("no es elegible", str(ctx.exception))

	def test_other_supplier_keeps_its_rate(self):
		doc = _Doc(
			supplier="Laboratorio",
			is_return=0,
			buying_price_list="Standard Buying",
			items=[_row("BF-1", rate=1500)],
		)
		changed = enforce_purchase_rates(
			doc,
			item_eligible=lambda _code: True,
			list_exists=True,
			rate_for_item=lambda _code: 990,
		)
		self.assertFalse(changed)
		self.assertEqual(doc.items[0].rate, 1500)

	def test_sale_of_cenabast_batch_uses_cenabast_venta(self):
		doc = _Doc(is_return=0, items=[_row("BF-1", rate=2000, batch_no="L1")])
		changed = enforce_sale_rates(
			doc,
			list_exists=True,
			rate_for_item=lambda _code: 1200,
			supplier_for_batch=lambda batch_no: CENABAST_SUPPLIER if batch_no == "L1" else None,
		)
		self.assertTrue(changed)
		self.assertEqual(doc.items[0].rate, 1200)

	def test_sale_blocks_when_cenabast_venta_is_missing(self):
		doc = _Doc(is_return=0, items=[_row("BF-1", batch_no="L1")])
		with self.assertRaises(CenabastRuleError) as ctx:
			enforce_sale_rates(
				doc,
				list_exists=False,
				rate_for_item=lambda _code: None,
				supplier_for_batch=lambda _batch: CENABAST_SUPPLIER,
			)
		self.assertIn(CENABAST_VENTA, str(ctx.exception))

	def test_sale_rejects_a_discount_and_a_mixed_line(self):
		discounted = _Doc(
			is_return=0,
			items=[_row("BF-1", batch_no="L1", discount_percentage=10)],
		)
		with self.assertRaises(CenabastRuleError) as discount:
			enforce_sale_rates(
				discounted,
				list_exists=True,
				rate_for_item=lambda _code: 1200,
				supplier_for_batch=lambda _batch: CENABAST_SUPPLIER,
			)
		self.assertIn("no admite descuento", str(discount.exception))

		mixed = _Doc(is_return=0, items=[_row("BF-1", batch_no="L1")])
		mixed.items[0].serial_and_batch_bundle = "BND-1"
		with self.assertRaises(CenabastRuleError) as mix:
			enforce_sale_rates(
				mixed,
				list_exists=True,
				rate_for_item=lambda _code: 1200,
				supplier_for_batch=lambda batch_no: CENABAST_SUPPLIER if batch_no == "L1" else "Otro",
				bundles={"BND-1": ["L2"]},
			)
		self.assertIn("mezcla", str(mix.exception))

	def test_other_origin_and_returns_keep_the_pharmacy_rate(self):
		doc = _Doc(is_return=0, items=[_row("BF-1", rate=2000, batch_no="L9")])
		changed = enforce_sale_rates(
			doc,
			list_exists=True,
			rate_for_item=lambda _code: 1200,
			supplier_for_batch=lambda _batch: "Laboratorio",
		)
		self.assertFalse(changed)
		self.assertEqual(doc.items[0].rate, 2000)

		returned = _Doc(is_return=1, items=[_row("BF-1", rate=2000, batch_no="L1")])
		changed = enforce_sale_rates(
			returned,
			list_exists=True,
			rate_for_item=lambda _code: 1200,
			supplier_for_batch=lambda _batch: CENABAST_SUPPLIER,
		)
		self.assertFalse(changed)
		self.assertEqual(returned.items[0].rate, 2000)

	def test_pos_quote_uses_cenabast_venta_when_the_batch_is_cenabast(self):
		"""El cajero ve Cenabast Venta al elegir el lote, antes de guardar."""
		self.assertEqual(quote_pos_line_rate(CENABAST_SUPPLIER, 6100, 3500), 3500)

	def test_pos_quote_uses_the_pharmacy_list_for_another_batch(self):
		self.assertEqual(quote_pos_line_rate(None, 6100, 3500), 6100)
		self.assertEqual(quote_pos_line_rate("Mediven", 6100, 3500), 6100)

	def test_pos_quote_requires_cenabast_venta(self):
		with self.assertRaises(CenabastRuleError) as missing:
			quote_pos_line_rate(CENABAST_SUPPLIER, 6100, None)
		self.assertIn(CENABAST_VENTA, str(missing.exception))

	def test_flag_off_still_sells_units_already_received_from_cenabast(self):
		"""El check se apaga. Lo ya recibido sigue a Cenabast Venta. Una compra nueva se rechaza."""
		purchase = _Doc(
			supplier=CENABAST_SUPPLIER,
			is_return=0,
			buying_price_list=CENABAST_COMPRA,
			items=[_row("BF-2067", rate=4000, batch_no="BF2067-CEN")],
		)
		with self.assertRaises(CenabastRuleError) as blocked:
			enforce_purchase_rates(
				purchase,
				item_eligible=lambda _code: False,
				list_exists=True,
				rate_for_item=lambda _code: 4000,
			)
		self.assertIn("no es elegible", str(blocked.exception))

		sale = _Doc(
			is_return=0,
			items=[
				_row("BF-2067", rate=15000, batch_no="BF2067-CEN"),
				_row("BF-2067", rate=15000, batch_no="BF2067-SALA"),
			],
		)
		enforce_sale_rates(
			sale,
			list_exists=True,
			rate_for_item=lambda _code: 9000,
			supplier_for_batch=lambda batch_no: CENABAST_SUPPLIER if batch_no == "BF2067-CEN" else None,
			item_eligible=lambda _code: False,
		)
		self.assertEqual(sale.items[0].rate, 9000)
		self.assertEqual(sale.items[1].rate, 15000)

	def test_flag_on_does_not_reprice_stock_already_in_the_store(self):
		"""El check se enciende. El lote que ya estaba en sala sigue a Standard Selling."""
		sale = _Doc(is_return=0, items=[_row("BF-2128", rate=6100, batch_no="BF2128-SALA")])
		changed = enforce_sale_rates(
			sale,
			list_exists=True,
			rate_for_item=lambda _code: 3500,
			supplier_for_batch=lambda _batch: None,
			item_eligible=lambda _code: True,
		)
		self.assertFalse(changed)
		self.assertEqual(sale.items[0].rate, 6100)

		stamped = plan_batch_supplier_stamps(
			[("BF-2128", ["BF2128-CEN"])],
			{"BF2128-CEN": None, "BF2128-SALA": None},
		)
		self.assertEqual(stamped, ["BF2128-CEN"])

	def test_venta_libre_balance_survives_the_flag_and_sells_out(self):
		"""Sin lote, el saldo guarda las unidades Cenabast aunque el check cambie."""
		balance = 0
		balance = receive_cenabast_balance(balance, 10, eligible=False, supplier="Mediven")
		self.assertEqual(balance, 0)

		balance = receive_cenabast_balance(balance, 50, eligible=True, supplier=CENABAST_SUPPLIER)
		balance = receive_cenabast_balance(balance, 4, eligible=True, supplier="Mediven")
		self.assertEqual(balance, 50)

		with self.assertRaises(CenabastRuleError):
			receive_cenabast_balance(balance, 20, eligible=False, supplier=CENABAST_SUPPLIER)
		self.assertEqual(balance, 50)

		balance, first = sell_cenabast_balance(balance, 50, pharmacy_rate=1500, cenabast_rate=900)
		self.assertEqual(balance, 0)
		self.assertEqual(first, [{"qty": 50, "rate": 900, "origin": CENABAST_SUPPLIER}])

		balance, second = sell_cenabast_balance(balance, 10, pharmacy_rate=1500, cenabast_rate=1200)
		self.assertEqual(balance, 0)
		self.assertEqual(second, [{"qty": 10, "rate": 1500, "origin": ""}])
