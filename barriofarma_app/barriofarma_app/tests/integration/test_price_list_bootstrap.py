"""Whiteboard #97: defaults y alta de Item con los controladores reales de ERPNext."""

import unittest
from unittest.mock import patch

import frappe

from barriofarma_app.barriofarma_app import install
from barriofarma_app.barriofarma_app.utils.domain import cenabast
from barriofarma_app.barriofarma_app.utils.setup import ensure_barriofarma_company as seed


def _insert_items(prefix):
	items = []
	for rate in (3500, 0):
		code = prefix + str(rate)
		item = frappe.get_doc({
			"doctype": "Item",
			"item_code": code,
			"item_name": code,
			"item_group": frappe.db.get_value("Item Group", {"is_group": 0}),
			"stock_uom": frappe.db.get_value("UOM", {"enabled": 1}),
			"is_sales_item": 1,
			"has_variants": 0,
			"custom_is_cenabast_eligible": 0,
			"custom_dispensing_type": "Venta Libre",
			"standard_rate": rate,
		}).insert(ignore_permissions=True)
		items.append(item.name)
	return items


def check_disposable_site(phase):
	"""Solo para el sitio desechable de la prueba completa de whiteboard #97."""
	if frappe.local.site != "barriofarma-qa.localhost":
		raise RuntimeError("Se requiere barriofarma-qa.localhost")
	check = unittest.TestCase()
	if phase == "preflight":
		for dt in ("Price List", "Item", "Item Price", "Company"):
			check.assertEqual(frappe.db.count(dt), 0, dt)
		return
	check.assertEqual(frappe.db.get_single_value("Buying Settings", "buying_price_list"), "Standard Buying")
	check.assertEqual(frappe.db.get_single_value("Selling Settings", "selling_price_list"), "Standard Selling")
	check.assertEqual(frappe.db.count("Price List"), 4)
	for name in ("Standard Buying", "Standard Selling", "Cenabast Compra", "Cenabast Venta"):
		buying = int(name in ("Standard Buying", "Cenabast Compra"))
		check.assertEqual(
			frappe.db.get_value("Price List", name, ["currency", "enabled", "buying", "selling"]),
			("CLP", 1, buying, 1 - buying),
			name,
		)
	check.assertEqual(frappe.db.get_single_value("Global Defaults", "default_currency"), "CLP")
	check.assertEqual(frappe.db.get_value("Company", "Barriofarma", "default_currency"), "CLP")
	leaves = frappe.get_all(
		"Warehouse", filters={"company": "Barriofarma", "is_group": 0},
		fields=["name", "warehouse_type", "parent_warehouse"],
	)
	root = frappe.db.get_value("Warehouse", {"company": "Barriofarma", "is_group": 1})
	check.assertTrue(root)
	expected = {f"{label} - BF" for label in seed.OPERATIONAL_WAREHOUSES}
	check.assertEqual(len(expected), 10)
	check.assertTrue(expected <= {row.name for row in leaves if row.parent_warehouse == root})
	transit = [row for row in leaves if row.warehouse_type == "Transit"]
	check.assertEqual(len(transit), 1)
	check.assertNotIn(transit[0].name, expected)
	check.assertEqual(transit[0].parent_warehouse, root)
	if phase == "import":
		check.assertEqual(frappe.db.count("Item Price"), 0)
		if not frappe.db.exists("UOM", {"enabled": 1}):
			frappe.get_doc({"doctype": "UOM", "uom_name": "Unidad", "enabled": 1}).insert()
		if not frappe.db.exists("Item Group", {"is_group": 0}):
			parent = frappe.db.get_value("Item Group", {"is_group": 1})
			if not parent:
				parent = frappe.get_doc({
					"doctype": "Item Group", "item_group_name": "All Item Groups", "is_group": 1
				}).insert().name
			frappe.get_doc({
				"doctype": "Item Group", "item_group_name": "BF97", "parent_item_group": parent
			}).insert()
		_insert_items("BF97-")
	check.assertEqual(frappe.db.count("Item"), 2)
	check.assertEqual(frappe.db.count("Item Price"), 1)
	item = frappe.db.get_value("Item", {"item_name": "BF97-3500"})
	check.assertTrue(item)
	check.assertEqual(
		frappe.db.get_value("Item Price", {"item_code": item}, ["price_list", "currency", "price_list_rate"]),
		("Standard Selling", "CLP", 3500),
	)


class TestPriceListBootstrap(unittest.TestCase):
	def setUp(self):
		# Espacio de nombres vacío sin borrar listas ni precios del sitio de pruebas.
		self.prefix = "BF97-" + frappe.generate_hash(length=8) + "-"
		self.names = [self.prefix + label for label in (
			"Standard Buying", "Standard Selling", "Cenabast Compra", "Cenabast Venta"
		)]
		frappe.db.savepoint("bf97")
		self.addCleanup(self.rollback)
		self.commit = self.enterContext(patch.object(frappe.db, "commit"))
		self.enterContext(patch.multiple(
			seed, BUYING_PRICE_LIST=self.names[0], SELLING_PRICE_LIST=self.names[1]
		))
		self.enterContext(patch.multiple(
			cenabast, CENABAST_COMPRA=self.names[2], CENABAST_VENTA=self.names[3]
		))
		self.settings = [
			("Buying Settings", "buying_price_list"),
			("Selling Settings", "selling_price_list"),
		]
		for dt, field in self.settings:
			frappe.db.set_single_value(dt, field, "")

	def rollback(self):
		frappe.db.rollback(save_point="bf97")
		for dt, _ in self.settings:
			frappe.clear_document_cache(dt, dt)

	def initialize(self):
		install.setup_cenabast_price_lists()
		self.commit.assert_not_called()
		seed.ensure_barriofarma_price_lists()
		self.commit.reset_mock()
		return [frappe.db.get_single_value(dt, field, cache=False) for dt, field in self.settings]

	def test_clean_defaults_and_item_import(self):
		self.assertEqual(self.initialize(), self.names[:2])
		for index, name in enumerate(self.names):
			self.assertEqual(
				frappe.db.get_value("Price List", name, ["currency", "enabled", "buying", "selling"]),
				("CLP", 1, 1 - index % 2, index % 2),
			)
		prices = {"price_list": ["in", self.names]}
		self.assertEqual(frappe.db.count("Item Price", prices), 0)
		items = _insert_items(self.prefix)

		def snapshot():
			return frappe.get_all(
				"Item Price",
				filters={"item_code": ["in", items]},
				fields=["item_code", "price_list", "currency", "price_list_rate", "name", "modified"],
				as_list=True,
			)

		before = snapshot()
		self.assertEqual(len(before), 1)
		self.assertEqual(tuple(before[0][:4]), (items[0], self.names[1], "CLP", 3500))
		self.assertEqual(self.initialize(), self.names[:2])
		self.assertEqual(snapshot(), before)
		self.assertEqual(frappe.db.count("Price List", {"name": ["in", self.names]}), 4)

	def test_explicit_cenabast_defaults_survive(self):
		cenabast.ensure_cenabast_price_lists()
		for (dt, field), name in zip(self.settings, self.names[2:]):
			frappe.db.set_single_value(dt, field, name)
		self.assertEqual(self.initialize(), self.names[2:])

	def test_only_missing_default_is_initialized(self):
		cenabast.ensure_cenabast_price_lists()
		frappe.db.set_single_value(*self.settings[0], "")
		self.assertEqual(self.initialize(), [self.names[0], self.names[3]])
