# -*- coding: utf-8 -*-
# Copyright (c) 2026, Barrio Farma and Contributors
# See license.txt

"""Almacen, listas y Chile Tax no se duplican en la segunda pasada."""

import sys
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

sys.modules.setdefault("frappe", MagicMock())

MODULE = "barriofarma_app.barriofarma_app.utils.setup.ensure_barriofarma_company"


class TestEnsureBarriofarmaDefaults(unittest.TestCase):
	@patch(f"{MODULE}.frappe")
	def test_operational_seed_repairs_inr_once_on_existing_company(self, mock_frappe):
		"""Whiteboard #95: sin wizard el Desk heredaba INR en UAT 0.0.21."""
		from barriofarma_app.barriofarma_app.utils.setup import ensure_barriofarma_company as seed

		db = mock_frappe.db
		db.exists.return_value = seed.COMPANY_NAME
		db.get_value.return_value = "CLP"
		defaults = {"currency": "INR"}
		settings = {"default_currency": "CLP"}
		mock_frappe.defaults.get_defaults_for.return_value = defaults
		db.get_single_value.side_effect = lambda dt, field, **kw: settings.get(field)
		db.set_single_value.side_effect = lambda dt, values: settings.update(values)
		db.set_default.side_effect = defaults.__setitem__

		with patch.multiple(
			seed,
			ensure_barriofarma_fiscal_year=MagicMock(),
			ensure_barriofarma_warehouse=MagicMock(),
			ensure_barriofarma_price_lists=MagicMock(),
			ensure_barriofarma_tax_accounts=MagicMock(),
			ensure_barriofarma_chile_tax=MagicMock(),
			ensure_barriofarma_purchase_tax=MagicMock(),
			ensure_barriofarma_party_types=MagicMock(),
			ensure_barriofarma_payable_account=MagicMock(),
		):
			seed.ensure_barriofarma_operational_records()
			seed.ensure_barriofarma_operational_records()

		self.assertEqual(defaults, {"company": "Barriofarma", "currency": "CLP"})
		self.assertEqual(settings, {"default_company": "Barriofarma", "default_currency": "CLP"})
		self.assertEqual(db.set_default.call_count, 2)
		db.set_single_value.assert_called_once()
		db.commit.assert_called_once()
		mock_frappe.get_doc.assert_not_called()

	@patch(f"{MODULE}.frappe")
	def test_empty_site_initializes_both_default_stores(self, mock_frappe):
		from barriofarma_app.barriofarma_app.utils.setup import ensure_barriofarma_company as seed

		db = mock_frappe.db
		db.get_value.return_value = "CLP"
		db.get_single_value.return_value = None
		mock_frappe.defaults.get_defaults_for.return_value = {}
		seed.ensure_barriofarma_global_defaults()

		db.set_single_value.assert_called_once_with(
			"Global Defaults", {"default_company": "Barriofarma", "default_currency": "CLP"}
		)
		db.set_default.assert_any_call("company", "Barriofarma")
		db.set_default.assert_any_call("currency", "CLP")

	@patch(f"{MODULE}.frappe")
	def test_preserves_explicit_site_defaults(self, mock_frappe):
		from barriofarma_app.barriofarma_app.utils.setup import ensure_barriofarma_company as seed

		db = mock_frappe.db
		db.get_value.return_value = "CLP"
		for defaults, settings in (
			({"company": "Otra"}, {}),
			({}, {"default_company": "Otra"}),
			({"currency": "USD"}, {}),
			({}, {"default_currency": "USD"}),
		):
			with self.subTest(defaults=defaults, settings=settings):
				mock_frappe.defaults.get_defaults_for.return_value = defaults
				db.get_single_value.side_effect = lambda dt, field, values=settings, **kw: values.get(field)
				seed.ensure_barriofarma_global_defaults()
				db.set_default.assert_not_called()
				db.set_single_value.assert_not_called()
				db.commit.assert_not_called()

	@patch(f"{MODULE}.frappe")
	def test_new_company_warehouses_and_second_pass(self, mock_frappe):
		"""Whiteboard #96: ERPNext ya creó la raíz, Stores y el tránsito estándar."""
		from barriofarma_app.barriofarma_app.utils.setup import ensure_barriofarma_company as seed

		rows = self._warehouse_tree(mock_frappe)
		rows.extend([
			{"name": "Stores - BF"},
			{"name": "Goods In Transit - BF", "warehouse_type": "Transit"},
		])
		result = seed.ensure_barriofarma_warehouse()
		self.assertEqual(result, {"created": True, "warehouse": "Sala de Ventas - BF"})
		self.assertEqual({r["name"] for r in rows[3:]}, {
			"Sala de Ventas - BF", "Bodega Principal - BF", "Recepción - BF", "Reparto - BF",
			"Refrigerados - BF", "Controlados - BF", "Cuarentena - BF", "Rechazados - BF",
			"Vencidos - BF", "Devoluciones - BF",
		})
		self.assertEqual(len(rows), 13)
		mock_frappe.db.commit.assert_called_once()
		mock_frappe.reset_mock()
		self.assertEqual(seed.ensure_barriofarma_warehouse(), {
			"created": False, "warehouse": "Sala de Ventas - BF",
		})
		mock_frappe.get_doc.assert_not_called()
		mock_frappe.db.set_value.assert_not_called()
		mock_frappe.db.commit.assert_not_called()

	@patch(f"{MODULE}.frappe")
	def test_warehouse_requires_company(self, mock_frappe):
		from barriofarma_app.barriofarma_app.utils.setup.ensure_barriofarma_company import (
			WAREHOUSE_DOCNAME,
			ensure_barriofarma_warehouse,
		)

		mock_frappe.db.exists.return_value = None

		result = ensure_barriofarma_warehouse()

		self.assertEqual(
			result,
			{"created": False, "warehouse": WAREHOUSE_DOCNAME, "reason": "company_missing"},
		)
		mock_frappe.get_doc.assert_not_called()

	def _warehouse_tree(self, mock_frappe):
		rows = [{"name": "Todos - BF", "is_group": 1, "parent_warehouse": None}]
		mock_frappe.db.exists.side_effect = lambda dt, name: dt in ("Company", "Warehouse Type")

		def read(dt, filters, fields):
			self.assertEqual(dt, "Warehouse")
			self.assertEqual(filters, {"company": "Barriofarma"})
			return [{key: row.get(key) for key in fields} for row in rows]

		def make_doc(payload):
			self.assertEqual(payload["doctype"], "Warehouse")
			self.assertEqual(payload["company"], "Barriofarma")
			self.assertEqual(payload["parent_warehouse"], "Todos - BF")
			self.assertFalse(payload["is_group"])
			doc = MagicMock()
			doc.name = payload["warehouse_name"] + " - BF"

			def insert(ignore_permissions=False):
				self.assertTrue(ignore_permissions)
				self.assertTrue(doc.flags.ignore_inventory_account_validation)
				self.assertNotIn(doc.name, [r["name"] for r in rows])
				rows.append(dict(payload, name=doc.name))

			doc.insert.side_effect = insert
			return doc

		mock_frappe.get_all.side_effect = read
		mock_frappe.get_doc.side_effect = make_doc
		return rows

	@patch(f"{MODULE}.frappe")
	def test_partial_warehouse_tree(self, mock_frappe):
		"""Whiteboard #96: preservar nombres, subgrupos y tránsito localizado."""
		from barriofarma_app.barriofarma_app.utils.setup import ensure_barriofarma_company as seed

		rows = self._warehouse_tree(mock_frappe)
		rows.extend([
			{"name": "Zona - BF", "is_group": 1, "parent_warehouse": "Todos - BF"},
			{"name": "Sala de Ventas - BF", "parent_warehouse": "Zona - BF"},
			{"name": "Recepcion - BF"}, {"name": "Bodega - BF"},
			{"name": "En ruta - BF", "warehouse_type": "Transit"},
		])
		with patch.multiple(
			seed,
			ensure_barriofarma_global_defaults=MagicMock(),
			ensure_barriofarma_fiscal_year=MagicMock(),
			ensure_barriofarma_price_lists=MagicMock(),
			ensure_barriofarma_tax_accounts=MagicMock(),
			ensure_barriofarma_chile_tax=MagicMock(),
			ensure_barriofarma_purchase_tax=MagicMock(),
			ensure_barriofarma_party_types=MagicMock(),
			ensure_barriofarma_payable_account=MagicMock(),
		):
			result = seed.ensure_barriofarma_operational_records()
		self.assertFalse(result["company"]["created"])
		self.assertEqual(len(rows[6:]), 8)
		self.assertIn("Bodega Principal - BF", [r["name"] for r in rows])
		self.assertNotIn("Recepción - BF", [r["name"] for r in rows])
		mock_frappe.db.set_value.assert_not_called()

	@patch(f"{MODULE}.frappe")
	def test_missing_transit(self, mock_frappe):
		from barriofarma_app.barriofarma_app.utils.setup.ensure_barriofarma_company import (
			ensure_barriofarma_warehouse,
		)

		rows = self._warehouse_tree(mock_frappe)
		ensure_barriofarma_warehouse()
		ensure_barriofarma_warehouse()
		self.assertEqual(len(rows), 12)
		self.assertEqual(sum(r.get("warehouse_type") == "Transit" for r in rows), 1)

	@patch(f"{MODULE}.frappe")
	def test_group_conflict_stops_before_insert(self, mock_frappe):
		from barriofarma_app.barriofarma_app.utils.setup.ensure_barriofarma_company import (
			ensure_barriofarma_warehouse,
		)

		rows = self._warehouse_tree(mock_frappe)
		rows.append({"name": "Reparto - BF", "is_group": 1, "parent_warehouse": "Todos - BF"})
		mock_frappe.throw.side_effect = ValueError
		with self.assertRaises(ValueError):
			ensure_barriofarma_warehouse()
		mock_frappe.get_doc.assert_not_called()

	@patch(f"{MODULE}.frappe")
	def test_price_lists_second_call_does_not_insert(self, mock_frappe):
		from barriofarma_app.barriofarma_app.utils.setup.ensure_barriofarma_company import (
			BUYING_PRICE_LIST,
			SELLING_PRICE_LIST,
			ensure_barriofarma_price_lists,
		)

		mock_frappe.db.exists.return_value = "exists"
		mock_frappe.db.get_single_value.side_effect = lambda dt, field: {
			("Buying Settings", "buying_price_list"): BUYING_PRICE_LIST,
			("Selling Settings", "selling_price_list"): SELLING_PRICE_LIST,
		}[(dt, field)]

		result = ensure_barriofarma_price_lists()

		self.assertEqual(result, {"created": [], "defaults_set": []})
		mock_frappe.get_doc.assert_not_called()
		mock_frappe.db.set_single_value.assert_not_called()
		mock_frappe.db.commit.assert_not_called()

	@patch(f"{MODULE}.frappe")
	def test_creates_buying_and_selling_lists(self, mock_frappe):
		from barriofarma_app.barriofarma_app.utils.setup.ensure_barriofarma_company import (
			BUYING_PRICE_LIST,
			SELLING_PRICE_LIST,
			ensure_barriofarma_price_lists,
		)

		created_names = set()
		mock_frappe.db.exists.side_effect = lambda dt, name=None: name if name in created_names else None
		mock_frappe.db.get_single_value.return_value = None

		def _get_doc(payload):
			doc = MagicMock()
			doc.name = payload["price_list_name"]
			doc.insert.side_effect = lambda ignore_permissions=False: created_names.add(doc.name)
			return doc

		mock_frappe.get_doc.side_effect = _get_doc

		result = ensure_barriofarma_price_lists()

		payloads = [call.args[0] for call in mock_frappe.get_doc.call_args_list]
		self.assertEqual(
			[(row["price_list_name"], row["buying"], row["selling"], row["currency"]) for row in payloads],
			[
				(BUYING_PRICE_LIST, 1, 0, "CLP"),
				(SELLING_PRICE_LIST, 0, 1, "CLP"),
			],
		)
		self.assertEqual(result["created"], [BUYING_PRICE_LIST, SELLING_PRICE_LIST])
		self.assertEqual(result["defaults_set"], ["buying_price_list", "selling_price_list"])
		mock_frappe.db.commit.assert_called_once()

	@patch(f"{MODULE}.frappe")
	def test_chile_tax_second_call_does_not_insert(self, mock_frappe):
		from barriofarma_app.barriofarma_app.utils.setup.ensure_barriofarma_company import (
			COMPANY_NAME,
			TAX_TEMPLATE_NAME,
			ensure_barriofarma_chile_tax,
		)

		mock_frappe.db.exists.side_effect = lambda dt, name=None: {
			("Company", COMPANY_NAME): COMPANY_NAME,
			("Sales Taxes and Charges Template", TAX_TEMPLATE_NAME): TAX_TEMPLATE_NAME,
		}.get((dt, name))
		row = SimpleNamespace(
			description="IVA 19%",
			included_in_print_rate=1,
			rate=19,
			account_head="Impuestos por Pagar / IVA a Pagar - BF",
		)
		doc = MagicMock()
		doc.name = TAX_TEMPLATE_NAME
		doc.taxes = [row]
		mock_frappe.get_doc.return_value = doc
		mock_frappe.db.get_value.return_value = row.account_head

		result = ensure_barriofarma_chile_tax()

		self.assertEqual(result, {"created": False, "template": TAX_TEMPLATE_NAME})
		doc.save.assert_not_called()
		doc.insert.assert_not_called()
		mock_frappe.db.commit.assert_not_called()

	@patch(f"{MODULE}.frappe")
	def test_chile_tax_skips_when_iva_account_is_missing(self, mock_frappe):
		from barriofarma_app.barriofarma_app.utils.setup.ensure_barriofarma_company import (
			COMPANY_NAME,
			TAX_TEMPLATE_NAME,
			ensure_barriofarma_chile_tax,
		)

		mock_frappe.db.exists.side_effect = lambda dt, name=None: (
			COMPANY_NAME if dt == "Company" else None
		)
		mock_frappe.db.get_value.return_value = None

		result = ensure_barriofarma_chile_tax()

		self.assertEqual(
			result,
			{"created": False, "template": TAX_TEMPLATE_NAME, "reason": "iva_account_missing"},
		)
		mock_frappe.get_doc.assert_not_called()

	@patch(f"{MODULE}.frappe")
	def test_creates_chile_tax_with_included_iva(self, mock_frappe):
		from barriofarma_app.barriofarma_app.utils.setup.ensure_barriofarma_company import (
			COMPANY_NAME,
			IVA_ACCOUNT_NAME,
			IVA_DESCRIPTION,
			IVA_RATE,
			TAX_TEMPLATE_NAME,
			TAX_TEMPLATE_TITLE,
			ensure_barriofarma_chile_tax,
		)

		account = f"{IVA_ACCOUNT_NAME} - BF"
		mock_frappe.db.exists.side_effect = lambda dt, name=None: (
			COMPANY_NAME if dt == "Company" else None
		)
		mock_frappe.db.get_value.return_value = account
		doc = MagicMock()
		doc.name = TAX_TEMPLATE_NAME
		mock_frappe.get_doc.return_value = doc

		result = ensure_barriofarma_chile_tax()

		payload = mock_frappe.get_doc.call_args.args[0]
		self.assertEqual(payload["title"], TAX_TEMPLATE_TITLE)
		self.assertEqual(payload["company"], COMPANY_NAME)
		self.assertEqual(payload["is_default"], 1)
		row = payload["taxes"][0]
		self.assertEqual(row["account_head"], account)
		self.assertEqual(row["description"], IVA_DESCRIPTION)
		self.assertEqual(row["rate"], IVA_RATE)
		self.assertEqual(row["included_in_print_rate"], 1)
		self.assertEqual(row["charge_type"], "On Net Total")
		mock_frappe.db.get_value.assert_called_once_with(
			"Account",
			{"account_name": IVA_ACCOUNT_NAME, "company": COMPANY_NAME},
			"name",
		)
		doc.insert.assert_called_once_with(ignore_permissions=True)
		self.assertEqual(result, {"created": True, "template": TAX_TEMPLATE_NAME})

	@patch(f"{MODULE}.frappe")
	def test_aligns_wizard_vat_row_to_included_iva(self, mock_frappe):
		from barriofarma_app.barriofarma_app.utils.setup.ensure_barriofarma_company import (
			COMPANY_NAME,
			IVA_DESCRIPTION,
			TAX_TEMPLATE_NAME,
			ensure_barriofarma_chile_tax,
		)

		account = "Impuestos por Pagar / IVA a Pagar - BF"
		mock_frappe.db.exists.side_effect = lambda dt, name=None: {
			("Company", COMPANY_NAME): COMPANY_NAME,
			("Sales Taxes and Charges Template", TAX_TEMPLATE_NAME): TAX_TEMPLATE_NAME,
		}.get((dt, name))
		mock_frappe.db.get_value.return_value = account
		row = SimpleNamespace(
			description="VAT @ 19.0",
			included_in_print_rate=0,
			rate=19,
			account_head="VAT - BF",
			charge_type="On Net Total",
		)
		doc = MagicMock()
		doc.name = TAX_TEMPLATE_NAME
		doc.taxes = [row]
		mock_frappe.get_doc.return_value = doc

		result = ensure_barriofarma_chile_tax()

		self.assertEqual(row.description, IVA_DESCRIPTION)
		self.assertEqual(row.included_in_print_rate, 1)
		self.assertEqual(row.account_head, account)
		doc.save.assert_called_once_with(ignore_permissions=True)
		doc.insert.assert_not_called()
		self.assertEqual(result, {"created": False, "updated": True, "template": TAX_TEMPLATE_NAME})
