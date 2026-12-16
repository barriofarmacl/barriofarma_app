# -*- coding: utf-8 -*-
"""Shims for Frappe API moves across v15/v16 desk boot surfaces.

Whiteboard #98: ``frappe.boot.get_sidebar_items`` was removed; desk sidebars for
smoke/verify MUST use ``get_module_sidebars`` and keep lowercase keys for the
existing UAT evidence contract (`selling` / `stock`).
"""


def get_allowed_report_names():
	"""Report names visible to the current session user."""
	try:
		from frappe.boot import get_allowed_report_names as boot_fn

		return boot_fn()
	except ImportError:
		from frappe.desk.desk_views import DeskViews

		return DeskViews.get_allowed_report_names()


def get_workspace_sidebar_items():
	"""Workspace pages permitted for the current user (desk sidebar source)."""
	try:
		from frappe.desk.desktop import get_workspace_sidebar_items as desktop_fn

		return desktop_fn()
	except ImportError:
		from frappe.desk.desktop import get_workspaces

		return get_workspaces()


def get_sidebar_items_for_user():
	"""Sidebar link groups keyed by shell/module label (lowercase).

	Uses ``frappe.boot.get_module_sidebars`` (Frappe 16.54+ public boot API).
	Keys are normalized with ``str.lower`` so callers keep indexing ``selling`` /
	``stock`` as in the legacy ``title.lower()`` payload.

	MUST NOT import ``frappe.boot.get_sidebar_items`` — that symbol no longer
	exists on boot (``desk.doctype.sidebar.sidebar.get_sidebar_items`` is a
	different helper with a different return shape).
	"""
	from frappe.boot import get_module_sidebars

	payload = get_module_sidebars() or {}
	return {str(key).lower(): value for key, value in payload.items()}
