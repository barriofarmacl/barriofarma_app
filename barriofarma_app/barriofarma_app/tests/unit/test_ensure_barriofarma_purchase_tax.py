# -*- coding: utf-8 -*-
# Copyright (c) 2026, Barrio Farma and Contributors
# See license.txt

"""Regresión whiteboard #99: plantilla de compra y tipado de cuentas IVA."""

import sys
import unittest
from unittest.mock import MagicMock, patch

sys.modules.setdefault("frappe", MagicMock())

MODULE = "barriofarma_app.barriofarma_app.utils.setup.ensure_barriofarma_company"


class TestEnsureBarriofarmaPurchaseTax(unittest.TestCase):
	@patch(f"{MODULE}.frappe")
	def test_tax_accounts_creates_iva_credito_and_types_tax_accounts(self, mock_frappe):
		from barriofarma_app.barriofarma_app.utils.setup.ensure_barriofarma_company import (
			COMPANY_NAME,
			IVA_ACCOUNT_NAME,
			IVA_CREDITO_ACCOUNT_NAME,
			IVA_CREDITO_PARENT_ACCOUNT_NAME,
			ensure_barriofarma_tax_accounts,
		)

		mock_frappe.db.exists.return_value = COMPANY_NAME
		created_names = set()

		def _get_value(doctype, filters, fieldname=None, as_dict=False):
			if doctype != "Account":
				return None
			acc_name = filters.get("account_name")
			if fieldname == "name":
				if acc_name == IVA_CREDITO_ACCOUNT_NAME:
					return f"{IVA_CREDITO_ACCOUNT_NAME} - BF" if acc_name in created_names else None
				if acc_name == IVA_CREDITO_PARENT_ACCOUNT_NAME and filters.get("is_group") == 1:
					return "Cuentas por Cobrar - BF"
				return None
			if as_dict:
				return {
					"name": f"{acc_name} - BF",
					"account_type": "",
					"root_type": "",
					"report_type": "Profit and Loss",
				}
			return None

		def _get_doc(payload):
			doc = MagicMock()
			doc.name = f"{payload['account_name']} - BF"

			def _insert(ignore_permissions=False):
				self.assertTrue(ignore_permissions)
				created_names.add(payload["account_name"])

			doc.insert.side_effect = _insert
			return doc

		mock_frappe.db.get_value.side_effect = _get_value
		mock_frappe.get_doc.side_effect = _get_doc

		result = ensure_barriofarma_tax_accounts()

		self.assertEqual(result["created"], [f"{IVA_CREDITO_ACCOUNT_NAME} - BF"])
		self.assertIn(f"{IVA_ACCOUNT_NAME} - BF", result["updated"])
		self.assertIn(f"{IVA_CREDITO_ACCOUNT_NAME} - BF", result["updated"])
		payload = mock_frappe.get_doc.call_args.args[0]
		self.assertEqual(payload["parent_account"], "Cuentas por Cobrar - BF")
		self.assertEqual(payload["account_type"], "Tax")
		self.assertEqual(payload["root_type"], "Asset")
		self.assertEqual(payload["report_type"], "Balance Sheet")
		mock_frappe.db.commit.assert_called_once()

	@patch(f"{MODULE}.frappe")
	def test_purchase_tax_creates_template_with_iva_credito(self, mock_frappe):
		from barriofarma_app.barriofarma_app.utils.setup.ensure_barriofarma_company import (
			COMPANY_NAME,
			IVA_ACCOUNT_NAME,
			IVA_CREDITO_ACCOUNT_NAME,
			TAX_TEMPLATE_NAME,
			ensure_barriofarma_purchase_tax,
		)

		mock_frappe.db.exists.side_effect = lambda dt, name=None: (
			COMPANY_NAME if dt == "Company" else None
		)
		mock_frappe.db.get_value.return_value = f"{IVA_CREDITO_ACCOUNT_NAME} - BF"
		doc = MagicMock()
		doc.name = TAX_TEMPLATE_NAME
		mock_frappe.get_doc.return_value = doc

		result = ensure_barriofarma_purchase_tax()

		self.assertEqual(result, {"created": True, "template": TAX_TEMPLATE_NAME})
		payload = mock_frappe.get_doc.call_args.args[0]
		self.assertEqual(payload["doctype"], "Purchase Taxes and Charges Template")
		self.assertEqual(payload["is_default"], 1)
		row = payload["taxes"][0]
		self.assertEqual(row["account_head"], f"{IVA_CREDITO_ACCOUNT_NAME} - BF")
		self.assertNotEqual(row["account_head"], f"{IVA_ACCOUNT_NAME} - BF")
		self.assertEqual(row["rate"], 19)
		self.assertEqual(row["included_in_print_rate"], 0)
		mock_frappe.db.commit.assert_called_once()

	@patch(f"{MODULE}.ensure_barriofarma_purchase_tax", return_value={"created": True})
	@patch(f"{MODULE}.ensure_barriofarma_chile_tax", return_value={"created": False})
	@patch(f"{MODULE}.ensure_barriofarma_payable_account", return_value={"default_set": False})
	@patch(f"{MODULE}.ensure_barriofarma_party_types", return_value={"created": []})
	@patch(f"{MODULE}.ensure_barriofarma_tax_accounts", return_value={"created": [], "updated": []})
	@patch(f"{MODULE}.ensure_barriofarma_price_lists", return_value={"created": []})
	@patch(f"{MODULE}.ensure_barriofarma_warehouse", return_value={"created": False})
	@patch(f"{MODULE}.ensure_barriofarma_fiscal_year", return_value={"created": False})
	@patch(f"{MODULE}.ensure_barriofarma_global_defaults", return_value={"updated": False})
	@patch(f"{MODULE}.ensure_barriofarma_company", return_value={"created": False})
	def test_operational_records_includes_tax_accounts_and_purchase_tax(self, *_mocks):
		from barriofarma_app.barriofarma_app.utils.setup.ensure_barriofarma_company import (
			ensure_barriofarma_operational_records,
		)

		result = ensure_barriofarma_operational_records()

		self.assertIn("tax_accounts", result)
		self.assertIn("tax_template", result)
		self.assertIn("purchase_tax_template", result)


if __name__ == "__main__":
	unittest.main()
