# -*- coding: utf-8 -*-
# Copyright (c) 2026, Barrio Farma and Contributors
# See license.txt

"""Module Profile guarda block_modules. No tiene child table roles."""

import unittest
from unittest.mock import MagicMock, patch

from barriofarma_app.barriofarma_app.utils.permissions.setup_user_profiles import (
	USER_PROFILES,
	create_or_update_module_profile,
	ensure_module_profiles,
	profile_module_sets,
)


class TestModuleProfileBlockModules(unittest.TestCase):
	def test_administrativo_blocks_modules_outside_the_profile(self):
		universe = {
			"Selling",
			"Buying",
			"Stock",
			"Accounts",
			"Desk",
			"Barriofarma App",
			"Assets",
			"CRM",
		}
		allowed, blocked = profile_module_sets(USER_PROFILES["Perfil Administrativo"], universe)

		self.assertIn("Accounts", allowed)
		self.assertIn("Stock", allowed)
		self.assertIn("Desk", allowed)
		self.assertIn("Assets", blocked)
		self.assertIn("CRM", blocked)
		self.assertNotIn("Accounts", blocked)

	@patch("barriofarma_app.barriofarma_app.utils.permissions.setup_user_profiles.frappe")
	def test_writer_appends_block_modules_not_roles(self, mock_frappe):
		doc = MagicMock()
		doc.name = "Module Profile - Perfil Administrativo"
		doc.get.return_value = []
		mock_frappe.db.exists.return_value = "Module Profile - Perfil Administrativo"
		mock_frappe.get_doc.return_value = doc

		create_or_update_module_profile(doc.name, ["Assets", "CRM"])

		appended = [call.args[0] for call in doc.append.call_args_list]
		self.assertEqual(appended, ["block_modules", "block_modules"])
		self.assertNotIn("roles", appended)
		doc.save.assert_called_once_with(ignore_permissions=True)

	@patch("barriofarma_app.barriofarma_app.utils.permissions.setup_user_profiles.frappe")
	def test_create_inserts_block_modules_once(self, mock_frappe):
		mock_frappe.db.exists.return_value = None
		doc = MagicMock()
		mock_frappe.get_doc.return_value = doc

		create_or_update_module_profile("Module Profile - Perfil Operativo", ["Assets", "Users"])

		payload = mock_frappe.get_doc.call_args.args[0]
		self.assertEqual(
			[row["module"] for row in payload["block_modules"]],
			["Assets", "Users"],
		)
		doc.insert.assert_called_once_with(ignore_permissions=True)
		doc.save.assert_not_called()

	def test_informatica_keeps_users_and_other_cargos_block_it(self):
		universe = {
			"Buying",
			"Selling",
			"Stock",
			"Accounts",
			"Setup",
			"Users",
			"Desk",
			"Assets",
			"CRM",
		}
		allowed, blocked = profile_module_sets(USER_PROFILES["Perfil Informática"], universe)
		self.assertIn("Users", allowed)
		self.assertNotIn("Users", blocked)

		for profile_name in (
			"Perfil Farmacéutico",
			"Perfil Auxiliar",
			"Perfil Bodeguero",
			"Perfil Administrativo",
			"Perfil Contabilidad",
		):
			_allowed, cargo_blocked = profile_module_sets(USER_PROFILES[profile_name], universe)
			self.assertIn("Users", cargo_blocked, profile_name)

	@patch(
		"barriofarma_app.barriofarma_app.utils.permissions.setup_user_profiles.installed_profile_module_names",
		return_value={"Users", "Buying", "Selling", "Stock", "Accounts", "Setup", "Desk", "Assets"},
	)
	@patch(
		"barriofarma_app.barriofarma_app.utils.permissions.setup_user_profiles.create_or_update_module_profile"
	)
	@patch("barriofarma_app.barriofarma_app.utils.permissions.setup_user_profiles.frappe")
	def test_ensure_writes_every_profile_without_touching_users(
		self, mock_frappe, mock_writer, _known
	):
		result = ensure_module_profiles()

		written = [call.args[0] for call in mock_writer.call_args_list]
		self.assertEqual(len(written), len(USER_PROFILES))
		self.assertEqual(len(result["module_profiles"]), len(USER_PROFILES))
		informatica = next(call for call in mock_writer.call_args_list if call.args[0].endswith("Informática"))
		self.assertNotIn("Users", informatica.args[1])
		farmaceutico = next(call for call in mock_writer.call_args_list if call.args[0].endswith("Farmacéutico"))
		self.assertIn("Users", farmaceutico.args[1])
		mock_frappe.get_doc.assert_not_called()
