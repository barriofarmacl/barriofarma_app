# -*- coding: utf-8 -*-
# Copyright (c) 2026, Barrio Farma and Contributors
# See license.txt

"""Farmacéutico y Auxiliar no listan otros User. Informática sí."""

import unittest
from unittest.mock import patch

from barriofarma_app.barriofarma_app.utils.permissions.user_visibility import (
	get_permission_query_conditions,
)


class TestUserVisibility(unittest.TestCase):
	def _condition(self, user, roles):
		with patch(
			"barriofarma_app.barriofarma_app.utils.permissions.user_visibility.frappe"
		) as mock_frappe:
			mock_frappe.get_roles.return_value = roles
			mock_frappe.db.escape.side_effect = lambda value: f"'{value}'"
			return get_permission_query_conditions(user)

	def test_farmaceutico_lists_only_self(self):
		user = "natalia.araya@barriofarma.cl"
		condition = self._condition(user, ["Farmacéutico", "All", "Guest", "Desk User"])
		self.assertEqual(condition, f"(`tabUser`.`name` = '{user}')")

	def test_auxiliar_lists_only_self(self):
		user = "daniela.araya@barriofarma.cl"
		condition = self._condition(user, ["Auxiliar", "All", "Guest", "Desk User"])
		self.assertEqual(condition, f"(`tabUser`.`name` = '{user}')")

	def test_informatica_and_system_manager_keep_the_directory(self):
		self.assertEqual(
			self._condition(
				"eduardo.araya@barriofarma.cl",
				["Informática", "System Manager", "Desk User"],
			),
			"",
		)
		self.assertEqual(
			self._condition("Administrator", ["Administrator", "System Manager"]),
			"",
		)
