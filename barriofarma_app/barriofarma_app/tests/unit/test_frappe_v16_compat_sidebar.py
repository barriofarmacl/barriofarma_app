# -*- coding: utf-8 -*-
# Copyright (c) 2026, Barrio Farma and Contributors
# See license.txt

"""Regresión whiteboard #98: sidebar compat sin frappe.boot.get_sidebar_items."""

from __future__ import annotations

import ast
import unittest
from pathlib import Path
from unittest.mock import patch


COMPAT_PATH = (
	Path(__file__).resolve().parents[2]
	/ "utils"
	/ "permissions"
	/ "frappe_v16_compat.py"
)


class TestFrappeV16CompatSidebar(unittest.TestCase):
	def test_compat_source_must_not_import_boot_get_sidebar_items(self):
		"""RED si alguien reintroduce `from frappe.boot import get_sidebar_items`."""
		tree = ast.parse(COMPAT_PATH.read_text(encoding="utf-8"))
		bad = []
		for node in ast.walk(tree):
			if isinstance(node, ast.ImportFrom) and node.module == "frappe.boot":
				for alias in node.names:
					if alias.name == "get_sidebar_items":
						bad.append(alias.name)
		self.assertEqual(
			bad,
			[],
			msg="frappe_v16_compat MUST NOT import get_sidebar_items from frappe.boot (#98)",
		)

	def test_get_sidebar_items_for_user_uses_module_sidebars_lowercase_keys(self):
		"""Contrato smoke UAT: claves selling/stock en minúsculas + items con link_to."""
		from barriofarma_app.barriofarma_app.utils.permissions import frappe_v16_compat as compat

		payload = {
			"Selling": {
				"items": [{"link_to": "point-of-sale", "label": "POS"}],
			},
			"Stock": {
				"items": [{"link_to": "Stock Reconciliation", "label": "SR"}],
			},
		}
		with patch.object(compat, "get_module_sidebars", create=True):
			# Patch where the function imports from
			with patch(
				"frappe.boot.get_module_sidebars",
				return_value=payload,
			):
				# Reload not needed; function imports inside body
				result = compat.get_sidebar_items_for_user()

		self.assertIn("selling", result)
		self.assertIn("stock", result)
		self.assertNotIn("Selling", result)
		pos = [i for i in result["selling"]["items"] if i.get("link_to") == "point-of-sale"]
		sr = [
			i
			for i in result["stock"]["items"]
			if i.get("link_to") == "Stock Reconciliation"
		]
		self.assertTrue(pos)
		self.assertTrue(sr)

	def test_get_sidebar_items_for_user_does_not_require_boot_get_sidebar_items(self):
		"""Si boot no exporta get_sidebar_items, el helper igual responde vía get_module_sidebars."""
		import frappe.boot as boot

		from barriofarma_app.barriofarma_app.utils.permissions import frappe_v16_compat as compat

		self.assertFalse(
			hasattr(boot, "get_sidebar_items"),
			msg="Entorno de prueba debe reflejar Frappe 16.54+ sin boot.get_sidebar_items",
		)
		result = compat.get_sidebar_items_for_user()
		self.assertIsInstance(result, dict)
		# Administrator en DEV tiene Selling/Stock
		self.assertIn("selling", result)
		self.assertIn("stock", result)


if __name__ == "__main__":
	unittest.main()
