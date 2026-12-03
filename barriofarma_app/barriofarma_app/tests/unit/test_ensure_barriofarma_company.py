# -*- coding: utf-8 -*-
# Copyright (c) 2026, Barrio Farma and Contributors
# See license.txt

"""La segunda pasada de ensure_barriofarma_company no inserta otra Company."""

import sys
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

# El venv del bench no esta en esta workstation. El modulo importa frappe al cargarse.
sys.modules.setdefault("frappe", MagicMock())

MODULE = "barriofarma_app.barriofarma_app.utils.setup.ensure_barriofarma_company"


class TestEnsureBarriofarmaCompany(unittest.TestCase):
	@patch(f"{MODULE}.frappe")
	def test_second_call_does_not_insert(self, mock_frappe):
		from barriofarma_app.barriofarma_app.utils.setup.ensure_barriofarma_company import (
			COMPANY_NAME,
			ensure_barriofarma_company,
		)

		mock_frappe.db.exists.return_value = "Barriofarma"

		result = ensure_barriofarma_company()

		self.assertEqual(result, {"created": False, "company": COMPANY_NAME})
		mock_frappe.db.exists.assert_called_once_with("Company", COMPANY_NAME)
		mock_frappe.get_doc.assert_not_called()
		mock_frappe.db.commit.assert_not_called()

	@patch(f"{MODULE}.frappe")
	def test_creates_company_with_chile_chart_once(self, mock_frappe):
		from barriofarma_app.barriofarma_app.utils.setup.ensure_barriofarma_company import (
			CHART_OF_ACCOUNTS,
			COMPANY_ABBR,
			COMPANY_NAME,
			ensure_barriofarma_company,
		)

		mock_frappe.db.exists.side_effect = lambda dt, name=None: (
			"Transit" if dt == "Warehouse Type" else None
		)
		mock_frappe.local.flags = SimpleNamespace(allow_unverified_charts=False)
		doc = MagicMock()
		doc.name = COMPANY_NAME

		def _insert(ignore_permissions=False):
			self.assertTrue(ignore_permissions)
			self.assertTrue(mock_frappe.local.flags.allow_unverified_charts)

		doc.insert.side_effect = _insert
		mock_frappe.get_doc.return_value = doc

		result = ensure_barriofarma_company()

		payload = mock_frappe.get_doc.call_args.args[0]
		self.assertEqual(payload["company_name"], COMPANY_NAME)
		self.assertEqual(payload["abbr"], COMPANY_ABBR)
		self.assertEqual(payload["country"], "Chile")
		self.assertEqual(payload["default_currency"], "CLP")
		self.assertEqual(payload["chart_of_accounts"], CHART_OF_ACCOUNTS)
		self.assertEqual(payload["create_chart_of_accounts_based_on"], "Standard Template")
		self.assertEqual(result, {"created": True, "company": COMPANY_NAME})
		doc.insert.assert_called_once()
		mock_frappe.db.commit.assert_called_once()
		self.assertFalse(mock_frappe.local.flags.allow_unverified_charts)

	@patch(f"{MODULE}.frappe")
	def test_creates_transit_warehouse_type_before_company(self, mock_frappe):
		from barriofarma_app.barriofarma_app.utils.setup.ensure_barriofarma_company import (
			COMPANY_NAME,
			ensure_barriofarma_company,
		)

		mock_frappe.db.exists.return_value = None
		mock_frappe.local.flags = SimpleNamespace(allow_unverified_charts=False)
		docs = []

		def _get_doc(payload):
			doc = MagicMock()
			doc.name = payload.get("name") or payload.get("company_name")
			docs.append(payload)
			return doc

		mock_frappe.get_doc.side_effect = _get_doc

		ensure_barriofarma_company()

		self.assertEqual(docs[0]["doctype"], "Warehouse Type")
		self.assertEqual(docs[0]["name"], "Transit")
		self.assertEqual(docs[1]["doctype"], "Company")
		self.assertEqual(docs[1]["company_name"], COMPANY_NAME)
