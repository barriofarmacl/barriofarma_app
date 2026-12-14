# -*- coding: utf-8 -*-

import sys
import unittest
from unittest.mock import MagicMock, patch

sys.modules.setdefault("frappe", MagicMock())

MODULE = "barriofarma_app.barriofarma_app.utils.permissions.setup_informatica_report_access"


class TestInformaticaReportAccess(unittest.TestCase):
	@patch(f"{MODULE}._clear_report_role_cache")
	@patch(f"{MODULE}._ensure_report_roles")
	@patch(f"{MODULE}.frappe")
	def test_adds_informatica_only_to_restricted_reports(self, mock_frappe, mock_ensure, _cache):
		from barriofarma_app.barriofarma_app.utils.permissions.setup_informatica_report_access import (
			INFORMATICA_ROLE,
			setup_informatica_report_access,
		)

		mock_frappe.get_all.return_value = [
			"Profit and Loss Statement",
			"Balance Sheet",
			"Profit and Loss Statement",
		]
		mock_ensure.return_value = [INFORMATICA_ROLE]

		added = setup_informatica_report_access()

		self.assertEqual(
			[call.args[0] for call in mock_ensure.call_args_list],
			["Balance Sheet", "Profit and Loss Statement"],
		)
		for call in mock_ensure.call_args_list:
			self.assertEqual(call.args[1], (INFORMATICA_ROLE,))
		self.assertEqual(added, ["Balance Sheet", "Profit and Loss Statement"])
		mock_frappe.db.commit.assert_called_once()

	@patch(f"{MODULE}._clear_report_role_cache")
	@patch(f"{MODULE}._ensure_report_roles")
	@patch(f"{MODULE}.frappe")
	def test_second_call_does_not_commit(self, mock_frappe, mock_ensure, mock_cache):
		from barriofarma_app.barriofarma_app.utils.permissions.setup_informatica_report_access import (
			setup_informatica_report_access,
		)

		mock_frappe.get_all.return_value = ["Trial Balance"]
		mock_ensure.return_value = []

		self.assertEqual(setup_informatica_report_access(), [])
		mock_frappe.db.commit.assert_not_called()
		mock_cache.assert_not_called()
