# -*- coding: utf-8 -*-
# Copyright (c) 2026, Barrio Farma and Contributors
# See license.txt

"""El directorio User lo ven Informática y System Manager.

El resto de los cargos solo alcanza su propia ficha. Frappe deja el permiso
de DocType en verdadero porque cada usuario puede guardar su registro, y sin
esta condición el listado devuelve a los demás.
"""

import frappe

USER_DIRECTORY_ROLES = frozenset({"System Manager", "Informática"})


def get_permission_query_conditions(user, doctype=None):
	user = user or frappe.session.user
	if user == "Administrator":
		return ""
	roles = set(frappe.get_roles(user))
	if roles & USER_DIRECTORY_ROLES:
		return ""
	return f"(`tabUser`.`name` = {frappe.db.escape(user)})"
