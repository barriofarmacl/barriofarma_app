# -*- coding: utf-8 -*-
# Copyright (c) 2026, Barrio Farma and Contributors
# See license.txt

"""Communication (Comunicaciones) no trae write en el permlevel 0.

System Manager puede leer y crear, pero el inbox llama a write. Sin esa
marca, Frappe responde que el usuario no tiene acceso al DocType.
"""

import frappe
from frappe.permissions import add_permission, update_permission_property

DOCTYPES = ("Communication",)
INFORMATICA_RIGHTS = ("read", "write", "create", "delete", "email")


def setup_informatica_communication_access():
	"""Idempotente: write para System Manager e Informática en Communication."""
	for doctype in DOCTYPES:
		update_permission_property(doctype, "System Manager", 0, "write", 1)
		add_permission(doctype, "Informática", 0)
		for right in INFORMATICA_RIGHTS:
			update_permission_property(doctype, "Informática", 0, right, 1)
	frappe.db.commit()
	frappe.clear_cache(doctype="Communication")
