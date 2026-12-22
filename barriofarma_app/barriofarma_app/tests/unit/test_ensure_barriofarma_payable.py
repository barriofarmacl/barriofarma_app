# -*- coding: utf-8 -*-
# Copyright (c) 2026, Barrio Farma and Contributors
# See license.txt

"""Regresión whiteboard #99: Party Type y cuenta por pagar para guardar la OC."""

import sys
import unittest
from unittest.mock import MagicMock, patch

sys.modules.setdefault("frappe", MagicMock())

MODULE = "barriofarma_app.barriofarma_app.utils.setup.ensure_barriofarma_company"


class TestEnsureBarriofarmaPayable(unittest.TestCase):
	@patch(f"{MODULE}.frappe")
	def test_party_types_created_when_table_is_empty(self, mock_frappe):
		from barriofarma_app.barriofarma_app.utils.setup.ensure_barriofarma_company import (
			PARTY_TYPE_SPEC,
			ensure_barriofarma_party_types,
		)

		mock_frappe.db.exists.return_value = None
		inserted = []

		def _get_doc(payload):
			doc = MagicMock()
			doc.name = payload["party_type"]

			def _insert(ignore_permissions=False):
				self.assertTrue(ignore_permissions)
				inserted.append((payload["party_type"], payload["account_type"]))

			doc.insert.side_effect = _insert
			return doc

		mock_frappe.get_doc.side_effect = _get_doc

		result = ensure_barriofarma_party_types()

		self.assertEqual(result["created"], [party for party, _account in PARTY_TYPE_SPEC])
		self.assertEqual(inserted, list(PARTY_TYPE_SPEC))
		self.assertEqual(
			dict(PARTY_TYPE_SPEC),
			{
				"Customer": "Receivable",
				"Supplier": "Payable",
				"Employee": "Payable",
				"Shareholder": "Payable",
			},
		)
		mock_frappe.db.commit.assert_called_once()

	@patch(f"{MODULE}.frappe")
	def test_party_types_idempotent_when_already_typed(self, mock_frappe):
		from barriofarma_app.barriofarma_app.utils.setup.ensure_barriofarma_company import (
			PARTY_TYPE_SPEC,
			ensure_barriofarma_party_types,
		)

		typed = dict(PARTY_TYPE_SPEC)
		mock_frappe.db.exists.return_value = "Supplier"
		mock_frappe.db.get_value.side_effect = lambda dt, name, field: typed.get(name)

		result = ensure_barriofarma_party_types()

		self.assertEqual(result, {"created": [], "updated": []})
		mock_frappe.get_doc.assert_not_called()
		mock_frappe.db.set_value.assert_not_called()
		mock_frappe.db.commit.assert_not_called()

	@patch(f"{MODULE}.frappe")
	def test_payable_account_typed_and_company_default_set(self, mock_frappe):
		from barriofarma_app.barriofarma_app.utils.setup.ensure_barriofarma_company import (
			COMPANY_NAME,
			PAYABLE_ACCOUNT_NAME,
			PAYABLE_GROUP_ACCOUNT_NAME,
			ensure_barriofarma_payable_account,
		)

		mock_frappe.db.exists.return_value = COMPANY_NAME
		leaf = f"{PAYABLE_ACCOUNT_NAME} - BF"
		group = f"{PAYABLE_GROUP_ACCOUNT_NAME} - BF"

		def _get_value(doctype, filters, fieldname=None, as_dict=False):
			if doctype == "Company":
				return None
			if doctype != "Account":
				return None
			if filters.get("account_name") == PAYABLE_GROUP_ACCOUNT_NAME:
				row = {
					"name": group,
					"account_type": "",
					"root_type": "",
					"report_type": "Profit and Loss",
				}
			elif filters.get("account_name") == PAYABLE_ACCOUNT_NAME:
				row = {
					"name": leaf,
					"account_type": "",
					"root_type": "",
					"report_type": "Profit and Loss",
				}
			else:
				return None
			if as_dict:
				return row
			return row.get(fieldname) if isinstance(fieldname, str) else row["name"]

		mock_frappe.db.get_value.side_effect = _get_value

		result = ensure_barriofarma_payable_account()

		self.assertEqual(result["updated"], [group, leaf])
		self.assertTrue(result["default_set"])
		self.assertEqual(result["account"], leaf)
		set_calls = {
			(call.args[0], call.args[1]): call.args[2]
			for call in mock_frappe.db.set_value.call_args_list
		}
		self.assertEqual(
			set_calls[("Account", group)],
			{"root_type": "Liability", "report_type": "Balance Sheet"},
		)
		self.assertEqual(
			set_calls[("Account", leaf)],
			{
				"account_type": "Payable",
				"root_type": "Liability",
				"report_type": "Balance Sheet",
			},
		)
		self.assertEqual(set_calls[("Company", COMPANY_NAME)], {"default_payable_account": leaf})
		mock_frappe.db.commit.assert_called_once()

	@patch(f"{MODULE}.frappe")
	def test_payable_default_not_overwritten(self, mock_frappe):
		from barriofarma_app.barriofarma_app.utils.setup.ensure_barriofarma_company import (
			COMPANY_NAME,
			PAYABLE_ACCOUNT_NAME,
			PAYABLE_GROUP_ACCOUNT_NAME,
			ensure_barriofarma_payable_account,
		)

		mock_frappe.db.exists.return_value = COMPANY_NAME
		leaf = f"{PAYABLE_ACCOUNT_NAME} - BF"
		group = f"{PAYABLE_GROUP_ACCOUNT_NAME} - BF"

		def _get_value(doctype, filters, fieldname=None, as_dict=False):
			if doctype == "Company":
				return "Otra cuenta por pagar - BF"
			if filters.get("account_name") == PAYABLE_GROUP_ACCOUNT_NAME:
				return {
					"name": group,
					"account_type": "",
					"root_type": "Liability",
					"report_type": "Balance Sheet",
				}
			return {
				"name": leaf,
				"account_type": "Payable",
				"root_type": "Liability",
				"report_type": "Balance Sheet",
			}

		mock_frappe.db.get_value.side_effect = _get_value

		result = ensure_barriofarma_payable_account()

		self.assertEqual(result["updated"], [])
		self.assertFalse(result["default_set"])
		mock_frappe.db.set_value.assert_not_called()
		mock_frappe.db.commit.assert_not_called()

	@patch(f"{MODULE}.ensure_barriofarma_payable_account", return_value={"default_set": True})
	@patch(f"{MODULE}.ensure_barriofarma_party_types", return_value={"created": ["Supplier"]})
	@patch(f"{MODULE}.ensure_barriofarma_purchase_tax", return_value={"created": False})
	@patch(f"{MODULE}.ensure_barriofarma_chile_tax", return_value={"created": False})
	@patch(f"{MODULE}.ensure_barriofarma_tax_accounts", return_value={"created": [], "updated": []})
	@patch(f"{MODULE}.ensure_barriofarma_price_lists", return_value={"created": []})
	@patch(f"{MODULE}.ensure_barriofarma_warehouse", return_value={"created": False})
	@patch(f"{MODULE}.ensure_barriofarma_fiscal_year", return_value={"created": False})
	@patch(f"{MODULE}.ensure_barriofarma_global_defaults", return_value={"updated": False})
	@patch(f"{MODULE}.ensure_barriofarma_company", return_value={"created": False})
	def test_operational_records_includes_party_types_and_payable(self, *_mocks):
		from barriofarma_app.barriofarma_app.utils.setup.ensure_barriofarma_company import (
			ensure_barriofarma_operational_records,
		)

		result = ensure_barriofarma_operational_records()

		self.assertIn("party_types", result)
		self.assertIn("payable_account", result)


if __name__ == "__main__":
	unittest.main()
