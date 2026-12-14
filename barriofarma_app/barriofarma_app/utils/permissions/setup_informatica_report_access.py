# -*- coding: utf-8 -*-
# Copyright (c) 2026, Barrio Farma and Contributors
# See license.txt

"""Informática entra a todo reporte que ERPNext restringe por rol.

Leer el DocType Report no alcanza. Si el reporte tiene filas en ``roles``,
Frappe exige uno de esos roles. Los estados contables (Cuenta de pérdidas y
ganancias, Balance Sheet, Trial Balance) solo traen Accounts User y Accounts
Manager.
"""

import frappe

from barriofarma_app.barriofarma_app.utils.permissions.setup_selling_dashboard_access import (
	_ensure_report_roles,
)
from barriofarma_app.barriofarma_app.utils.permissions.setup_buying_dashboard_access import (
	_clear_report_role_cache,
)

INFORMATICA_ROLE = "Informática"


def setup_informatica_report_access():
	"""Idempotente: agrega Informática a cada Report que ya tiene roles."""
	report_names = sorted(
		set(
			frappe.get_all(
				"Has Role",
				filters={"parenttype": "Report", "parentfield": "roles"},
				pluck="parent",
			)
		)
	)
	added = []
	for report_name in report_names:
		roles_added = _ensure_report_roles(report_name, (INFORMATICA_ROLE,))
		if roles_added:
			added.append(report_name)

	if added:
		frappe.db.commit()
		_clear_report_role_cache()

	return added
