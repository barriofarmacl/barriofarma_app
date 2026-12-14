app_name = "barriofarma_app"
app_title = "Barriofarma App"
app_publisher = "eaa"
app_description = "frontend para farmacias barriofarma"
app_email = "eduardo.araya@barriofarma.cl"
app_license = "mit"
# required_apps = []

# Splash (F5) y favicon de la pestaña. ERPNext publica los suyos en
# website_context; esta app va despues en installed_apps y queda el ultimo valor.
website_context = {
	"favicon": "/assets/barriofarma_app/images/bf-apps-icon.svg",
	"splash_image": "/assets/barriofarma_app/images/bf-apps-icon.svg",
}

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
app_include_css = "/assets/barriofarma_app/css/barriofarma_pos.css?v=20260813h"
app_include_js = [
	"/assets/barriofarma_app/js/pos_shelf_info.js?v=20261214b",
	"/assets/barriofarma_app/js/barriofarma_number_card_clp.js",
]

# include js, css files in header of web template
# web_include_css = "/assets/barriofarma_app/css/barriofarma_app.css"
# web_include_js = "/assets/barriofarma_app/js/barriofarma_app.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "barriofarma_app/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
page_js = {
	"stock-balance": "public/js/stock_balance_move_item.js",
	"point-of-sale": [
		"public/js/pos_opening_entry_message.js",
		"public/js/pos_invoice_receta.js",
		"public/js/pos_cenabast_rate.js",
		"public/js/pos_receta_fields.js",
		"public/js/pos_payment_numpad.js",
		"public/js/pos_payment_numpad_patch.js",
		"public/js/pos_past_order_filter.js",
		"public/js/pos_turnos_v3.js",
	],
}

# include js in doctype views
doctype_js = {
	"Stock Reconciliation": "public/js/stock_reconciliation_shelf.js",
	"Purchase Receipt": "public/js/purchase_receipt_shelf.js",
	"Stock Entry": "public/js/stock_entry_shelf.js",
	"User": "public/js/user_americas_timezone.js",
	"POS Invoice": "public/js/pos_invoice_receta.js",
}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "barriofarma_app/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# Jinja
# ----------

# add methods and filters to jinja environment
# (Print Format boleta SII vive en la app ``pagosbf`` cuando esta instalada.)

# Installation
# ------------

# before_install = "barriofarma_app.install.before_install"
after_install = "barriofarma_app.barriofarma_app.install.after_install"

# Story 8.1: Refinamiento de Gestión de Usuarios y Roles
# Configurar roles y permisos personalizados después de cada migración
after_migrate = "barriofarma_app.barriofarma_app.install.after_migrate"

# Fixtures
# --------
# Fixtures are documents or records that are automatically created/imported
# when installing the app or when running `bench --site [sitename] migrate`
# Custom Fields para DocType Item (DDD)
# Los fixtures ya están exportados en fixtures/custom_field.json
# Se importan automáticamente durante bench migrate
# Client Scripts para funcionalidades de UI (ej: auto-fill de barcode)
fixtures = ["Custom Field", "Client Script", "Report", "Property Setter"]

# Uninstallation
# ------------

# before_uninstall = "barriofarma_app.uninstall.before_uninstall"
# after_uninstall = "barriofarma_app.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "barriofarma_app.utils.before_app_install"
# after_app_install = "barriofarma_app.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "barriofarma_app.utils.before_app_uninstall"
# after_app_uninstall = "barriofarma_app.utils.after_app_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "barriofarma_app.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

permission_query_conditions = {
	"User": "barriofarma_app.barriofarma_app.utils.permissions.user_visibility.get_permission_query_conditions",
}

has_permission = {
	"Purchase Receipt": "barriofarma_app.barriofarma_app.validations.purchase_receipt_permissions.has_permission",
}

# DocType Class
# ---------------
# Override standard doctype classes

override_doctype_class = {
	"Desktop Icon": "barriofarma_app.barriofarma_app.overrides.desktop_icon.DesktopIcon",
	"Item": "barriofarma_app.barriofarma_app.overrides.item.Item",
	"Purchase Receipt": "barriofarma_app.barriofarma_app.overrides.purchase_receipt.PurchaseReceipt",
	"Stock Entry": "barriofarma_app.barriofarma_app.overrides.stock_entry.StockEntry",
	"Sales Invoice": "barriofarma_app.barriofarma_app.overrides.sales_invoice.SalesInvoice",
	"POS Invoice": "barriofarma_app.barriofarma_app.overrides.pos_invoice.POSInvoice",
	"Stock Reconciliation": "barriofarma_app.barriofarma_app.overrides.stock_reconciliation.StockReconciliation",
}

# Document Events
# ---------------
# Hook on document methods and events

doc_events = {
	"User": {
		"before_insert": [
			"barriofarma_app.barriofarma_app.validations.user_timezone.apply_default_user_timezone",
		],
		"validate": [
			"barriofarma_app.barriofarma_app.validations.user_timezone.validate_user_americas_timezone",
		],
	},
	"POS Invoice": {
		"validate": [
			"barriofarma_app.barriofarma_app.validations.receta_medica_validation.validate_receta_medica_validity",
			"barriofarma_app.barriofarma_app.validations.stock_availability.validate_stock_availability",
			"barriofarma_app.barriofarma_app.validations.patient_data.validate_patient_data_required",
			"barriofarma_app.barriofarma_app.validations.discount_limits.validate_discount_limits",
			"barriofarma_app.barriofarma_app.validations.expired_products.validate_expired_products_in_invoice",
			"barriofarma_app.barriofarma_app.validations.traceability.validate_batch_required_for_sale",
			"barriofarma_app.barriofarma_app.utils.domain.control_level_audit.validate_control_level_change_reason_doc_event",
			"barriofarma_app.barriofarma_app.utils.domain.cenabast.enforce_cenabast_sale_price",
		],
		"on_submit": [
			"barriofarma_app.barriofarma_app.validations.receta_medica_validation.update_receta_medica_dispensation",
			"barriofarma_app.barriofarma_app.utils.domain.control_level_audit.detect_and_log_control_level_changes_doc_event",
		],
	},
	# Precio de compra = Farmaceutico, precio de venta = Administracion (whiteboard #89).
	# Item Price es un unico DocType: la division por lista buying/selling no es expresable con DocPerm.
	"Item Price": {
		"validate": [
			"barriofarma_app.barriofarma_app.validations.item_price_ownership.validate_item_price_ownership",
		],
		"on_trash": [
			"barriofarma_app.barriofarma_app.validations.item_price_ownership.validate_item_price_ownership",
		],
	},
	"Item": {
		"validate": [
			"barriofarma_app.barriofarma_app.validations.item_price_ownership.validate_item_standard_rate_owner",
		],
	},
	"Purchase Order": {
		"validate": [
			"barriofarma_app.barriofarma_app.utils.domain.cenabast.enforce_cenabast_purchase_price",
		],
	},
	"Purchase Receipt": {
		"validate": [
			"barriofarma_app.barriofarma_app.utils.domain.cenabast.enforce_cenabast_purchase_price",
		],
		"on_submit": [
			"barriofarma_app.barriofarma_app.utils.domain.cenabast.stamp_cenabast_batches",
		],
	},
	"Sales Invoice": {
		"validate": [
			"barriofarma_app.barriofarma_app.utils.domain.cenabast.enforce_cenabast_sale_price",
		],
	},
}

# Scheduled Tasks
# ---------------
# Story 6.2: Alertas de Productos Próximos a Caducar

scheduler_events = {
	"daily": [
		"barriofarma_app.barriofarma_app.tasks.expiry_alerts.check_expiring_products"
	]
}

# Testing
# -------

before_tests = "barriofarma_app.barriofarma_app.install.before_tests"

# Overriding Methods
# ------------------------------
override_whitelisted_methods = {
	"erpnext.stock.doctype.purchase_receipt.purchase_receipt.make_purchase_invoice": "barriofarma_app.barriofarma_app.overrides.purchase_receipt.make_purchase_invoice",
	"erpnext.selling.page.point_of_sale.point_of_sale.get_items": "barriofarma_app.barriofarma_app.api.pos_items.get_items",
	"erpnext.selling.page.point_of_sale.point_of_sale.get_past_order_list": "barriofarma_app.barriofarma_app.api.pos_past_orders.get_past_order_list",
}

# API Whitelist
# -------------
# Story 6.2: Alertas de Productos Próximos a Caducar
whitelisted_methods = {
	"barriofarma_app.barriofarma_app.api.expiry_alerts.get_expiry_alerts_summary": ["System Manager", "Stock Manager", "Stock User"],
	"barriofarma_app.barriofarma_app.api.expiry_alerts.get_item_expiry_status": ["System Manager", "Stock Manager", "Stock User"]
}
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "barriofarma_app.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["barriofarma_app.utils.before_request"]
# after_request = ["barriofarma_app.utils.after_request"]

# Job Events
# ----------
# before_job = ["barriofarma_app.utils.before_job"]
# after_job = ["barriofarma_app.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"barriofarma_app.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

boot_session = [
	"barriofarma_app.barriofarma_app.utils.permissions.desktop_icons_v16.filter_boot_desktop_icons",
	"barriofarma_app.barriofarma_app.utils.desk.apps_screen_brand.apply_apps_screen_brand",
	"barriofarma_app.barriofarma_app.utils.inicio.inicio_features.inject_inicio_boot_session",
]

update_website_context = [
	"barriofarma_app.barriofarma_app.utils.desk.apps_screen_brand.apply_public_brand",
]

website_route_rules = [
	{"from_route": "/inicio/<path:app_path>", "to_route": "inicio"},
	{"from_route": "/turno", "to_route": "inicio"},
	{"from_route": "/pantalla", "to_route": "inicio"},
]

from barriofarma_app.barriofarma_app.utils.permissions.desktop_icons_v16 import (
	register_desktop_icon_v16_patch,
)
from barriofarma_app.barriofarma_app.utils.setup.wkhtmltopdf_local_host import (
	patch_pdfkit_from_string,
)

register_desktop_icon_v16_patch()
patch_pdfkit_from_string()
