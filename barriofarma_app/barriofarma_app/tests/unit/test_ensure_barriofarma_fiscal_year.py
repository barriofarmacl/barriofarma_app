# -*- coding: utf-8 -*-
# Copyright (c) 2026, Barrio Farma and Contributors
# See license.txt

"""El año fiscal calendario no se duplica si ya cubre hoy."""

import sys
import unittest
from datetime import date
from unittest.mock import MagicMock, patch

sys.modules.setdefault("frappe", MagicMock())

MODULE = "barriofarma_app.barriofarma_app.utils.setup.ensure_barriofarma_company"
TODAY = date(2026, 12, 3)


def _pin_today(mock_frappe):
	mock_frappe.utils.today.return_value = TODAY.isoformat()
	mock_frappe.utils.getdate.side_effect = lambda value: date.fromisoformat(str(value)[:10])


class TestEnsureBarriofarmaFiscalYear(unittest.TestCase):
	@patch(f"{MODULE}.frappe")
	def test_requires_company(self, mock_frappe):
		from barriofarma_app.barriofarma_app.utils.setup.ensure_barriofarma_company import (
			ensure_barriofarma_fiscal_year,
		)

		mock_frappe.db.exists.return_value = None

		result = ensure_barriofarma_fiscal_year()

		self.assertEqual(result, {"created": False, "fiscal_year": None, "reason": "company_missing"})
		mock_frappe.get_all.assert_not_called()
		mock_frappe.get_doc.assert_not_called()

	@patch(f"{MODULE}.frappe")
	def test_second_call_keeps_year_that_covers_today(self, mock_frappe):
		from barriofarma_app.barriofarma_app.utils.setup.ensure_barriofarma_company import (
			COMPANY_NAME,
			ensure_barriofarma_fiscal_year,
		)

		_pin_today(mock_frappe)
		mock_frappe.db.exists.return_value = COMPANY_NAME

		def _get_all(doctype, **kwargs):
			if doctype == "Fiscal Year":
				return ["2026"]
			return [COMPANY_NAME]

		mock_frappe.get_all.side_effect = _get_all

		result = ensure_barriofarma_fiscal_year()

		self.assertEqual(result, {"created": False, "fiscal_year": "2026"})
		mock_frappe.get_doc.assert_not_called()
		mock_frappe.db.commit.assert_not_called()

	@patch(f"{MODULE}.frappe")
	def test_global_year_also_counts(self, mock_frappe):
		from barriofarma_app.barriofarma_app.utils.setup.ensure_barriofarma_company import (
			COMPANY_NAME,
			ensure_barriofarma_fiscal_year,
		)

		_pin_today(mock_frappe)
		mock_frappe.db.exists.return_value = COMPANY_NAME
		mock_frappe.get_all.side_effect = lambda doctype, **kwargs: ["2026"] if doctype == "Fiscal Year" else []

		result = ensure_barriofarma_fiscal_year()

		self.assertEqual(result, {"created": False, "fiscal_year": "2026"})
		mock_frappe.get_doc.assert_not_called()

	@patch(f"{MODULE}.frappe")
	def test_year_of_another_company_does_not_block(self, mock_frappe):
		from barriofarma_app.barriofarma_app.utils.setup.ensure_barriofarma_company import (
			COMPANY_NAME,
			ensure_barriofarma_fiscal_year,
		)

		_pin_today(mock_frappe)

		def _exists(doctype, name=None):
			if doctype == "Company":
				return COMPANY_NAME
			return None

		def _get_all(doctype, **kwargs):
			if doctype == "Fiscal Year":
				return ["2026-otra"]
			return ["Otra"]

		mock_frappe.db.exists.side_effect = _exists
		mock_frappe.get_all.side_effect = _get_all
		doc = MagicMock()
		doc.name = "2026"
		mock_frappe.get_doc.return_value = doc

		result = ensure_barriofarma_fiscal_year()

		self.assertEqual(result["created"], True)
		self.assertEqual(mock_frappe.get_doc.call_args.args[0]["year"], "2026")

	@patch(f"{MODULE}.frappe")
	def test_creates_calendar_year_for_barriofarma(self, mock_frappe):
		from barriofarma_app.barriofarma_app.utils.setup.ensure_barriofarma_company import (
			COMPANY_NAME,
			ensure_barriofarma_fiscal_year,
		)

		_pin_today(mock_frappe)

		def _exists(doctype, name=None):
			if doctype == "Company":
				return COMPANY_NAME
			return None

		mock_frappe.db.exists.side_effect = _exists
		mock_frappe.get_all.return_value = []
		doc = MagicMock()
		doc.name = "2026"
		mock_frappe.get_doc.return_value = doc

		result = ensure_barriofarma_fiscal_year()

		payload = mock_frappe.get_doc.call_args.args[0]
		self.assertEqual(payload["year"], "2026")
		self.assertEqual(payload["year_start_date"], "2026-01-01")
		self.assertEqual(payload["year_end_date"], "2026-12-31")
		self.assertEqual(payload["companies"], [{"company": COMPANY_NAME}])
		doc.insert.assert_called_once_with(ignore_permissions=True)
		mock_frappe.db.commit.assert_called_once()
		self.assertEqual(result, {"created": True, "fiscal_year": "2026"})

	@patch(f"{MODULE}.frappe")
	def test_does_not_insert_when_calendar_name_is_taken(self, mock_frappe):
		from barriofarma_app.barriofarma_app.utils.setup.ensure_barriofarma_company import (
			COMPANY_NAME,
			ensure_barriofarma_fiscal_year,
		)

		_pin_today(mock_frappe)

		def _exists(doctype, name=None):
			if doctype == "Company":
				return COMPANY_NAME
			if doctype == "Fiscal Year" and name == "2026":
				return "2026"
			return None

		mock_frappe.db.exists.side_effect = _exists
		mock_frappe.get_all.return_value = []

		result = ensure_barriofarma_fiscal_year()

		self.assertEqual(result, {"created": False, "fiscal_year": "2026", "reason": "name_taken"})
		mock_frappe.get_doc.assert_not_called()
		mock_frappe.db.commit.assert_not_called()
