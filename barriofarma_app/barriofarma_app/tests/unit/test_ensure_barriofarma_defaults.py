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
	def test_warehouse_second_call_does_not_insert(self, mock_frappe):
		from barriofarma_app.barriofarma_app.utils.setup.ensure_barriofarma_company import (
			COMPANY_NAME,
			WAREHOUSE_DOCNAME,
			ensure_barriofarma_warehouse,
		)

		mock_frappe.db.exists.side_effect = lambda dt, name=None: {
			("Company", COMPANY_NAME): COMPANY_NAME,
			("Warehouse", WAREHOUSE_DOCNAME): WAREHOUSE_DOCNAME,
		}.get((dt, name))

		result = ensure_barriofarma_warehouse()

		self.assertEqual(result, {"created": False, "warehouse": WAREHOUSE_DOCNAME})
		mock_frappe.get_doc.assert_not_called()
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

	@patch(f"{MODULE}.frappe")
	def test_creates_sales_floor_warehouse(self, mock_frappe):
		from barriofarma_app.barriofarma_app.utils.setup.ensure_barriofarma_company import (
			COMPANY_NAME,
			WAREHOUSE_DOCNAME,
			WAREHOUSE_NAME,
			ensure_barriofarma_warehouse,
		)

		mock_frappe.db.exists.side_effect = lambda dt, name=None: (
			COMPANY_NAME if dt == "Company" else None
		)
		doc = MagicMock()
		doc.name = WAREHOUSE_DOCNAME

		def _insert(ignore_permissions=False):
			self.assertTrue(ignore_permissions)
			self.assertTrue(doc.flags.ignore_inventory_account_validation)

		doc.insert.side_effect = _insert
		mock_frappe.get_doc.return_value = doc

		result = ensure_barriofarma_warehouse()

		payload = mock_frappe.get_doc.call_args.args[0]
		self.assertEqual(payload["warehouse_name"], WAREHOUSE_NAME)
		self.assertEqual(payload["company"], COMPANY_NAME)
		doc.insert.assert_called_once_with(ignore_permissions=True)
		self.assertEqual(result, {"created": True, "warehouse": WAREHOUSE_DOCNAME})
		mock_frappe.db.commit.assert_called_once()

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
