# -*- coding: utf-8 -*-
# Copyright (c) 2026, Barrio Farma and Contributors
# See license.txt

"""Role Profile por cargo. El usuario enlaza uno; Frappe copia los roles al guardar."""

import unittest
from unittest.mock import MagicMock, patch

from barriofarma_app.barriofarma_app.utils.permissions.setup_user_profiles import (
	USER_PROFILES,
	create_or_update_role_profile,
	ensure_role_profiles,
	profile_role_names,
	role_profile_document_name,
	set_single_role_profile,
)


class TestRoleProfileLinks(unittest.TestCase):
	def test_cargo_role_sets_match_user_profiles(self):
		expected = {
			"Perfil Farmacéutico": {"Farmacéutico"},
			"Perfil Auxiliar": {"Auxiliar"},
			"Perfil Bodeguero": {"Bodeguero", "Purchase User", "Stock User"},
			"Perfil Contabilidad": {
				"Accounts Manager",
				"Accounts User",
				"Contabilidad",
				"Purchase User",
				"Sales User",
			},
			"Perfil Administrativo": {
				"Accounts Manager",
				"Accounts User",
				"Administrativo",
				"Contabilidad",
				"Purchase Manager",
				"Purchase Master Manager",
				"Purchase User",
				"Sales User",
				"Stock User",
			},
			"Perfil Informática": {
				"Dashboard Manager",
				"Informática",
				"System Manager",
				"Workspace Manager",
			},
		}
		for profile_name, roles in expected.items():
			self.assertEqual(profile_role_names(USER_PROFILES[profile_name]), roles, profile_name)
			self.assertNotIn("System Manager", profile_role_names(USER_PROFILES["Perfil Farmacéutico"]))

	@patch("barriofarma_app.barriofarma_app.utils.permissions.setup_user_profiles.frappe")
	def test_create_inserts_roles_once(self, mock_frappe):
		mock_frappe.db.exists.return_value = None
		doc = MagicMock()
		mock_frappe.get_doc.return_value = doc

		create_or_update_role_profile("Role Profile - Perfil Informática", ["Informática", "System Manager"])

		payload = mock_frappe.get_doc.call_args.args[0]
		self.assertEqual(payload["role_profile"], "Role Profile - Perfil Informática")
		self.assertEqual(
			[row["role"] for row in payload["roles"]],
			["Informática", "System Manager"],
		)
		doc.insert.assert_called_once_with(ignore_permissions=True)
		doc.save.assert_not_called()

	@patch(
		"barriofarma_app.barriofarma_app.utils.permissions.setup_user_profiles.create_or_update_role_profile"
	)
	@patch("barriofarma_app.barriofarma_app.utils.permissions.setup_user_profiles.frappe")
	def test_ensure_writes_every_cargo_without_touching_users(self, mock_frappe, mock_writer):
		result = ensure_role_profiles()

		self.assertEqual(len(mock_writer.call_args_list), len(USER_PROFILES))
		self.assertEqual(len(result["role_profiles"]), len(USER_PROFILES))
		informatica = next(
			call for call in mock_writer.call_args_list
			if call.args[0] == role_profile_document_name("Perfil Informática")
		)
		self.assertIn("System Manager", informatica.args[1])
		self.assertIn("Informática", informatica.args[1])
		mock_frappe.get_doc.assert_not_called()

	def test_set_single_role_profile_replaces_the_child_table(self):
		user = MagicMock()
		user.get.return_value = [MagicMock(role_profile="Purchase")]

		changed = set_single_role_profile(user, "Role Profile - Perfil Informática")

		self.assertTrue(changed)
		user.set.assert_called_once_with("role_profiles", [])
		user.append.assert_called_once_with(
			"role_profiles",
			{"role_profile": "Role Profile - Perfil Informática"},
		)

	def test_set_single_role_profile_is_idempotent(self):
		user = MagicMock()
		user.get.return_value = [MagicMock(role_profile="Role Profile - Perfil Auxiliar")]

		changed = set_single_role_profile(user, "Role Profile - Perfil Auxiliar")

		self.assertFalse(changed)
		user.set.assert_not_called()
		user.append.assert_not_called()
