# -*- coding: utf-8 -*-
# Copyright (c) 2026, Barrio Farma and Contributors
# Issue #68 — change permissions-fixtures-no-devmode
# Spec S2, S3, S9 — Custom DocPerm API without DocType.save on standard doctypes

import unittest
from unittest.mock import MagicMock, Mock, patch

MODULE = "barriofarma_app.barriofarma_app.utils.permissions.setup_permissions"


def _get_value_for_docperm(custom, is_submittable, custom_docperm_name=None, opposite_name=None):
	"""Imita frappe.db.get_value para set_docperm en 16.54.

	El grant borra primero la fila if_owner opuesta y despues lee custom / is_submittable.
	"""

	def get_value(doctype, filters=None, fieldname="name", *args, **kwargs):
		if doctype == "DocType" and fieldname == "custom":
			return custom
		if doctype == "DocType" and fieldname == "is_submittable":
			return is_submittable
		if doctype == "Custom DocPerm" and isinstance(filters, dict):
			if filters.get("if_owner"):
				return opposite_name
			return custom_docperm_name
		return None

	return get_value


class TestSetupPermissionsCustomDocperm(unittest.TestCase):
	@patch(f"{MODULE}.frappe.db.commit")
	@patch(f"{MODULE}.frappe.get_doc")
	@patch(f"{MODULE}.frappe.db.get_value")
	@patch(f"{MODULE}.frappe.db.exists")
	@patch(f"{MODULE}.frappe.permissions.setup_custom_perms")
	def test_set_docperm_standard_doctype_calls_setup_custom_perms(
		self, mock_setup_custom_perms, mock_exists, mock_get_value, mock_get_doc, mock_commit
	):
		from barriofarma_app.barriofarma_app.utils.permissions.setup_permissions import set_docperm

		mock_exists.return_value = True
		mock_get_value.side_effect = _get_value_for_docperm(custom=0, is_submittable=1)
		mock_cdp = MagicMock()
		mock_get_doc.return_value = mock_cdp

		result = set_docperm("Purchase Order", "Farmacéutico", ["R", "W", "C", "S"])

		self.assertTrue(result)
		mock_setup_custom_perms.assert_called_once_with("Purchase Order")
		for call in mock_get_doc.call_args_list:
			self.assertNotEqual(call.args[0], "DocType")

	@patch(f"{MODULE}.frappe.db.commit")
	@patch(f"{MODULE}.frappe.get_doc")
	@patch(f"{MODULE}.frappe.db.get_value")
	@patch(f"{MODULE}.frappe.db.exists")
	@patch(f"{MODULE}.frappe.permissions.setup_custom_perms")
	def test_set_docperm_standard_doctype_upserts_custom_docperm_row(
		self, mock_setup_custom_perms, mock_exists, mock_get_value, mock_get_doc, mock_commit
	):
		from barriofarma_app.barriofarma_app.utils.permissions.setup_permissions import set_docperm

		mock_exists.return_value = True
		mock_get_value.side_effect = _get_value_for_docperm(
			custom=0, is_submittable=1, custom_docperm_name="CDP-001"
		)

		mock_cdp = MagicMock()
		mock_get_doc.return_value = mock_cdp

		result = set_docperm("Purchase Order", "Farmacéutico", ["R", "W", "C", "S"])

		self.assertTrue(result)
		mock_cdp.save.assert_called_once_with(ignore_permissions=True)
		self.assertTrue(mock_cdp.read)
		self.assertTrue(mock_cdp.write)

	@patch(f"{MODULE}.frappe.db.commit")
	@patch(f"{MODULE}.frappe.delete_doc")
	@patch(f"{MODULE}.frappe.db.get_value")
	@patch(f"{MODULE}.frappe.db.exists")
	@patch(f"{MODULE}.frappe.permissions.setup_custom_perms")
	def test_set_docperm_empty_deletes_custom_row_only(
		self, mock_setup_custom_perms, mock_exists, mock_get_value, mock_delete_doc, mock_commit
	):
		from barriofarma_app.barriofarma_app.utils.permissions.setup_permissions import set_docperm

		mock_exists.return_value = True
		mock_get_value.side_effect = [0, "CDP-001"]

		result = set_docperm("Purchase Order", "Auxiliar", [])

		self.assertTrue(result)
		mock_setup_custom_perms.assert_not_called()
		mock_delete_doc.assert_called_once_with(
			"Custom DocPerm", "CDP-001", ignore_permissions=True, force=True
		)

	@patch(f"{MODULE}.frappe.db.commit")
	@patch(f"{MODULE}.frappe.delete_doc")
	@patch(f"{MODULE}.frappe.db.get_value")
	@patch(f"{MODULE}.frappe.db.exists")
	def test_set_docperm_empty_idempotent_when_row_missing(
		self, mock_exists, mock_get_value, mock_delete_doc, mock_commit
	):
		from barriofarma_app.barriofarma_app.utils.permissions.setup_permissions import set_docperm

		mock_exists.return_value = True
		mock_get_value.side_effect = [0, None, 0, None]

		self.assertTrue(set_docperm("Stock Entry", "Auxiliar", []))
		self.assertTrue(set_docperm("Stock Entry", "Auxiliar", []))
		mock_delete_doc.assert_not_called()

	@patch(f"{MODULE}.frappe.db.commit")
	@patch(f"{MODULE}.frappe.get_doc")
	@patch(f"{MODULE}.frappe.db.get_value")
	@patch(f"{MODULE}.frappe.db.exists")
	@patch(f"{MODULE}.frappe.permissions.setup_custom_perms")
	def test_set_docperm_idempotent_second_grant(
		self, mock_setup_custom_perms, mock_exists, mock_get_value, mock_get_doc, mock_commit
	):
		from barriofarma_app.barriofarma_app.utils.permissions.setup_permissions import set_docperm

		mock_exists.return_value = True
		mock_cdp = MagicMock()
		mock_get_doc.return_value = mock_cdp

		mock_get_value.side_effect = _get_value_for_docperm(
			custom=0, is_submittable=0, custom_docperm_name="CDP-001"
		)

		perms = ["R", "W"]
		self.assertTrue(set_docperm("Item", "Bodeguero", perms))
		self.assertTrue(set_docperm("Item", "Bodeguero", perms))
		self.assertEqual(mock_setup_custom_perms.call_count, 2)
		self.assertEqual(mock_cdp.save.call_count, 2)

	@patch(f"{MODULE}.frappe.permissions.setup_custom_perms")
	@patch(f"{MODULE}.frappe.db.exists")
	def test_set_docperm_skips_when_doctype_or_role_missing(self, mock_exists, mock_setup_custom_perms):
		from barriofarma_app.barriofarma_app.utils.permissions.setup_permissions import set_docperm

		mock_exists.return_value = False
		self.assertFalse(set_docperm("Missing DocType", "Farmacéutico", ["R"]))
		mock_setup_custom_perms.assert_not_called()

	@patch(f"{MODULE}.frappe.db.commit")
	@patch(f"{MODULE}.frappe.db.get_value")
	@patch(f"{MODULE}.frappe.db.exists")
	@patch(f"{MODULE}.frappe.permissions.setup_custom_perms")
	def test_custom_doctype_uses_legacy_doctype_save_path(
		self, mock_setup_custom_perms, mock_exists, mock_get_value, mock_commit
	):
		from barriofarma_app.barriofarma_app.utils.permissions.setup_permissions import set_docperm

		mock_exists.return_value = True
		mock_get_value.side_effect = _get_value_for_docperm(custom=1, is_submittable=0)

		mock_doctype_doc = MagicMock()
		mock_doctype_doc.permissions = []
		mock_doctype_doc.is_submittable = 0

		with patch(f"{MODULE}.frappe.get_doc", return_value=mock_doctype_doc):
			result = set_docperm("Custom Test Doc", "Farmacéutico", ["R", "W"])

		self.assertTrue(result)
		mock_setup_custom_perms.assert_not_called()
		mock_doctype_doc.save.assert_called_once_with(ignore_permissions=True)
