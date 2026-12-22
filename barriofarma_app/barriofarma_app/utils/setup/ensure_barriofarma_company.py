# -*- coding: utf-8 -*-
# Copyright (c) 2026, Barrio Farma and Contributors
# See license.txt

"""Company operativa Barriofarma, sin el setup wizard de ERPNext.

El wizard llama a ``setup_complete()`` y siembra cargos, etapas de venta y
clientes de muestra. Estas funciones insertan solo la Company, el año
fiscal calendario, las bodegas operativas, las listas Standard Buying y
Standard Selling, y la plantilla Chile Tax.
"""

import frappe

COMPANY_NAME = "Barriofarma"
COMPANY_ABBR = "BF"
CHART_OF_ACCOUNTS = "Chile - Plan de Cuentas"
WAREHOUSE_NAME = "Sala de Ventas"
WAREHOUSE_DOCNAME = f"{WAREHOUSE_NAME} - {COMPANY_ABBR}"
OPERATIONAL_WAREHOUSES = (
	WAREHOUSE_NAME,
	"Bodega Principal",
	"Recepción",
	"Reparto",
	"Refrigerados",
	"Controlados",
	"Cuarentena",
	"Rechazados",
	"Vencidos",
	"Devoluciones",
)
SELLING_PRICE_LIST = "Standard Selling"
BUYING_PRICE_LIST = "Standard Buying"
TAX_TEMPLATE_TITLE = "Chile Tax"
TAX_TEMPLATE_NAME = f"{TAX_TEMPLATE_TITLE} - {COMPANY_ABBR}"
IVA_ACCOUNT_NAME = "Impuestos por Pagar / IVA a Pagar"
IVA_CREDITO_ACCOUNT_NAME = "IVA Crédito Fiscal"
IVA_CREDITO_PARENT_ACCOUNT_NAME = "Cuentas por Cobrar"
IVA_DESCRIPTION = "IVA 19%"
IVA_RATE = 19
PARTY_TYPE_SPEC = (
	("Customer", "Receivable"),
	("Supplier", "Payable"),
	("Employee", "Payable"),
	("Shareholder", "Payable"),
)
PAYABLE_GROUP_ACCOUNT_NAME = "Cuentas por Pagar"
PAYABLE_ACCOUNT_NAME = "Cuentas por Pagar / Proveedores"
WAREHOUSE_TYPE_TRANSIT = "Transit"
TAX_ACCOUNTS_SPEC = (
	(IVA_ACCOUNT_NAME, "Tax", "Liability", "Balance Sheet"),
	("Impuestos por Pagar / Impuesto a la Renta a Pagar", "Tax", "Liability", "Balance Sheet"),
	(IVA_CREDITO_ACCOUNT_NAME, "Tax", "Asset", "Balance Sheet"),
	("Cuentas por Cobrar / Anticipo de Impuestos", "Tax", "Asset", "Balance Sheet"),
	("Gastos en Impuestos", "Tax", "Expense", "Profit and Loss"),
)


def ensure_barriofarma_company():
	"""Idempotente. La segunda llamada no inserta otra Company.

	El plan ``Chile - Plan de Cuentas`` vive en la carpeta unverified de
	ERPNext. ``allow_unverified_charts`` se prende solo durante el insert.
	"""
	if frappe.db.exists("Company", COMPANY_NAME):
		return {"created": False, "company": COMPANY_NAME}

	ensure_transit_warehouse_type()
	restore_tax_setup = _disable_erpnext_country_tax_template()
	frappe.local.flags.allow_unverified_charts = True
	try:
		company = frappe.get_doc(
			{
				"doctype": "Company",
				"company_name": COMPANY_NAME,
				"abbr": COMPANY_ABBR,
				"default_currency": "CLP",
				"country": "Chile",
				"create_chart_of_accounts_based_on": "Standard Template",
				"chart_of_accounts": CHART_OF_ACCOUNTS,
				"enable_perpetual_inventory": 1,
			}
		)
		company.insert(ignore_permissions=True)
	finally:
		frappe.local.flags.allow_unverified_charts = False
		if restore_tax_setup:
			module, original = restore_tax_setup
			module.setup_taxes_and_charges = original

	frappe.db.commit()
	return {"created": True, "company": company.name}


def ensure_transit_warehouse_type():
	"""ERPNext crea ``Goods In Transit`` al insertar la Company y exige este tipo.

	El wizard lo carga con los fixtures. Un sitio sin wizard no lo tiene.
	"""
	if frappe.db.exists("Warehouse Type", WAREHOUSE_TYPE_TRANSIT):
		return {"created": False, "warehouse_type": WAREHOUSE_TYPE_TRANSIT}

	warehouse_type = frappe.get_doc(
		{"doctype": "Warehouse Type", "name": WAREHOUSE_TYPE_TRANSIT}
	)
	warehouse_type.insert(ignore_permissions=True)
	return {"created": True, "warehouse_type": warehouse_type.name}


def _disable_erpnext_country_tax_template():
	"""El plan de Chile no tiene el grupo Duties and Taxes que el wizard busca.

	``setup_taxes_and_charges`` revienta con IndexError. La plantilla Chile Tax
	la escribe ``ensure_barriofarma_chile_tax``.
	"""
	try:
		from erpnext.setup.doctype.company import company as company_module
	except ImportError:
		return None

	original = company_module.setup_taxes_and_charges

	def _skip(company_name, country):
		return None

	company_module.setup_taxes_and_charges = _skip
	return company_module, original


def ensure_barriofarma_warehouse():
	"""Completa las hojas de BF sin cambiar padres ni nombres existentes."""
	if not frappe.db.exists("Company", COMPANY_NAME):
		return {"created": False, "warehouse": WAREHOUSE_DOCNAME, "reason": "company_missing"}

	rows = frappe.get_all(
		"Warehouse",
		filters={"company": COMPANY_NAME},
		fields=["name", "is_group", "parent_warehouse", "warehouse_type"],
	)
	roots = [r["name"] for r in rows if r["is_group"] and not r["parent_warehouse"]]
	if len(roots) != 1:
		frappe.throw("Se requiere una única raíz de almacenes para Barriofarma.")

	by_name = {r["name"]: r for r in rows}
	missing = []
	for label in OPERATIONAL_WAREHOUSES:
		row = by_name.get(f"{label} - {COMPANY_ABBR}")
		if label == "Recepción" and not row:
			row = by_name.get(f"Recepcion - {COMPANY_ABBR}")
		if not row:
			missing.append((label, None))
		elif row["is_group"] or row["warehouse_type"] == WAREHOUSE_TYPE_TRANSIT:
			frappe.throw(f"{row['name']} debe ser una bodega operativa no agrupadora ni de tránsito.")

	if not any(not r["is_group"] and r["warehouse_type"] == WAREHOUSE_TYPE_TRANSIT for r in rows):
		if any(f"{label} - {COMPANY_ABBR}" in by_name for label in ("Goods In Transit", "Tránsito")):
			frappe.throw("Revise el tipo del almacén de tránsito de Barriofarma antes de continuar.")
		ensure_transit_warehouse_type()
		missing.append(("Goods In Transit", WAREHOUSE_TYPE_TRANSIT))

	for label, warehouse_type in missing:
		warehouse = frappe.get_doc(
			{
				"doctype": "Warehouse",
				"warehouse_name": label,
				"company": COMPANY_NAME,
				"parent_warehouse": roots[0],
				"is_group": 0,
				"warehouse_type": warehouse_type,
			}
		)
		warehouse.flags.ignore_inventory_account_validation = True
		warehouse.insert(ignore_permissions=True)
	if missing:
		frappe.db.commit()
	return {"created": bool(missing), "warehouse": WAREHOUSE_DOCNAME}


def ensure_barriofarma_price_lists(*, commit=True):
	"""Listas que el codigo ya usa. No pisa un default que el sitio ya tenga."""
	created = []
	for name, buying, selling in (
		(BUYING_PRICE_LIST, 1, 0),
		(SELLING_PRICE_LIST, 0, 1),
	):
		if frappe.db.exists("Price List", name):
			continue
		frappe.get_doc(
			{
				"doctype": "Price List",
				"price_list_name": name,
				"currency": "CLP",
				"enabled": 1,
				"buying": buying,
				"selling": selling,
			}
		).insert(ignore_permissions=True)
		created.append(name)

	defaults_set = []
	for doctype, field, value in (
		("Buying Settings", "buying_price_list", BUYING_PRICE_LIST),
		("Selling Settings", "selling_price_list", SELLING_PRICE_LIST),
	):
		if frappe.db.get_single_value(doctype, field):
			continue
		if not frappe.db.exists("Price List", value):
			continue
		frappe.db.set_single_value(doctype, field, value)
		defaults_set.append(field)

	if commit and (created or defaults_set):
		frappe.db.commit()
	return {"created": created, "defaults_set": defaults_set}


def ensure_barriofarma_chile_tax():
	"""Plantilla ``Chile Tax - BF``. pagosbf la lee desde el POS Profile.

	La descripcion de la fila es ``IVA 19%`` y va incluida en el precio
	impreso. Si el plan de Chile no dejo la cuenta de IVA, no inserta.
	"""
	if not frappe.db.exists("Company", COMPANY_NAME):
		return {"created": False, "template": TAX_TEMPLATE_NAME, "reason": "company_missing"}

	account = frappe.db.get_value(
		"Account",
		{"account_name": IVA_ACCOUNT_NAME, "company": COMPANY_NAME},
		"name",
	)
	existing = frappe.db.exists("Sales Taxes and Charges Template", TAX_TEMPLATE_NAME)
	if existing:
		return _align_chile_tax(existing, account)

	if not account:
		return {"created": False, "template": TAX_TEMPLATE_NAME, "reason": "iva_account_missing"}

	template = frappe.get_doc(
		{
			"doctype": "Sales Taxes and Charges Template",
			"title": TAX_TEMPLATE_TITLE,
			"company": COMPANY_NAME,
			"is_default": 1,
			"taxes": [_chile_tax_row(account)],
		}
	)
	template.insert(ignore_permissions=True)
	frappe.db.commit()
	return {"created": True, "template": template.name}


def _chile_tax_row(account):
	return {
		"charge_type": "On Net Total",
		"account_head": account,
		"description": IVA_DESCRIPTION,
		"rate": IVA_RATE,
		"included_in_print_rate": 1,
	}


def _chile_tax_row_matches(row, account):
	rate = float(row.rate or 0)
	if row.description != IVA_DESCRIPTION or not row.included_in_print_rate or rate != float(IVA_RATE):
		return False
	if account and row.account_head != account:
		return False
	return True


def _align_chile_tax(name, account):
	"""El insert de Company puede dejar ``Chile Tax`` con la cuenta VAT del wizard.

	Si la fila ya es IVA 19% incluido en el precio, no se escribe.
	"""
	template = frappe.get_doc("Sales Taxes and Charges Template", name)
	if template.taxes and _chile_tax_row_matches(template.taxes[0], account):
		return {"created": False, "template": template.name}
	if not account and not template.taxes:
		return {"created": False, "template": name, "reason": "iva_account_missing"}

	if template.taxes:
		row = template.taxes[0]
		if account:
			row.account_head = account
		row.charge_type = "On Net Total"
		row.description = IVA_DESCRIPTION
		row.rate = IVA_RATE
		row.included_in_print_rate = 1
	else:
		template.append("taxes", _chile_tax_row(account))

	template.save(ignore_permissions=True)
	frappe.db.commit()
	return {"created": False, "updated": True, "template": template.name}


def ensure_barriofarma_fiscal_year():
	"""Año calendario que cubre hoy, ligado a Barriofarma.

	Un Fiscal Year sin filas en ``companies`` aplica a todas las empresas.
	Si uno de esos, o uno de Barriofarma, ya cubre hoy, no se inserta otro.
	"""
	if not frappe.db.exists("Company", COMPANY_NAME):
		return {"created": False, "fiscal_year": None, "reason": "company_missing"}

	today = frappe.utils.getdate(frappe.utils.today())
	covering = frappe.get_all(
		"Fiscal Year",
		filters={
			"disabled": 0,
			"year_start_date": ["<=", today],
			"year_end_date": [">=", today],
		},
		pluck="name",
	)
	for name in covering:
		companies = frappe.get_all(
			"Fiscal Year Company",
			filters={"parent": name},
			pluck="company",
		)
		if not companies or COMPANY_NAME in companies:
			return {"created": False, "fiscal_year": name}

	year = str(today.year)
	if frappe.db.exists("Fiscal Year", year):
		return {"created": False, "fiscal_year": year, "reason": "name_taken"}

	fiscal_year = frappe.get_doc(
		{
			"doctype": "Fiscal Year",
			"year": year,
			"year_start_date": f"{year}-01-01",
			"year_end_date": f"{year}-12-31",
			"companies": [{"company": COMPANY_NAME}],
		}
	)
	fiscal_year.insert(ignore_permissions=True)
	frappe.db.commit()
	return {"created": True, "fiscal_year": fiscal_year.name}


def ensure_barriofarma_global_defaults():
	"""Corrige el INR inicial del sitio sin wizard, sin tocar preferencias de usuario."""
	if frappe.db.get_value("Company", COMPANY_NAME, "default_currency") != "CLP":
		return {"updated": False, "reason": "company_currency_mismatch"}

	defaults = frappe.defaults.get_defaults_for()
	target = {"company": COMPANY_NAME, "currency": "CLP"}
	fields = {}
	for key, value in target.items():
		field = f"default_{key}"
		current = frappe.db.get_single_value("Global Defaults", field, cache=False)
		# No mezclar una empresa o moneda explícita de otro contexto con la semilla.
		allowed = (None, "", value, "INR") if key == "currency" else (None, "", value)
		if current not in allowed or defaults.get(key) not in allowed:
			return {"updated": False, "reason": f"custom_{key}"}
		if current != value:
			fields[field] = value

	# GlobalDefaults.save() también reconfigura redondeo e impresión.
	changes = {key: value for key, value in target.items() if defaults.get(key) != value}
	if fields:
		frappe.db.set_single_value("Global Defaults", fields)
	for key, value in changes.items():
		frappe.db.set_default(key, value)
	if fields or changes:
		frappe.db.commit()
	return {"updated": bool(fields or changes)}


def ensure_barriofarma_tax_accounts():
	"""Crea IVA Crédito Fiscal y tipa las cuentas de impuesto del plan chileno.

	Sin ``account_type='Tax'`` en las hojas, ``tax_account_query`` hace fallback
	sin filtro y muestra todo el plan de cuentas en Encabezado de Cuenta (#99).
	"""
	if not frappe.db.exists("Company", COMPANY_NAME):
		return {"created": [], "updated": [], "reason": "company_missing"}

	created = []
	updated = []

	if not frappe.db.get_value(
		"Account",
		{"account_name": IVA_CREDITO_ACCOUNT_NAME, "company": COMPANY_NAME},
		"name",
	):
		parent = frappe.db.get_value(
			"Account",
			{
				"account_name": IVA_CREDITO_PARENT_ACCOUNT_NAME,
				"company": COMPANY_NAME,
				"is_group": 1,
			},
			"name",
		)
		if parent:
			account = frappe.get_doc(
				{
					"doctype": "Account",
					"account_name": IVA_CREDITO_ACCOUNT_NAME,
					"parent_account": parent,
					"company": COMPANY_NAME,
					"is_group": 0,
					"account_type": "Tax",
					"root_type": "Asset",
					"report_type": "Balance Sheet",
				}
			)
			account.insert(ignore_permissions=True)
			created.append(account.name)

	for account_name, account_type, root_type, report_type in TAX_ACCOUNTS_SPEC:
		row = frappe.db.get_value(
			"Account",
			{"account_name": account_name, "company": COMPANY_NAME},
			["name", "account_type", "root_type", "report_type"],
			as_dict=True,
		)
		if not row:
			continue
		changes = {}
		if row.get("account_type") != account_type:
			changes["account_type"] = account_type
		if row.get("root_type") != root_type:
			changes["root_type"] = root_type
		if row.get("report_type") != report_type:
			changes["report_type"] = report_type
		if changes:
			frappe.db.set_value("Account", row["name"], changes)
			updated.append(row["name"])

	if created or updated:
		frappe.db.commit()
	return {"created": created, "updated": updated}


def ensure_barriofarma_purchase_tax():
	"""Plantilla de compra ``Chile Tax - BF`` con IVA Crédito Fiscal 19% (#99)."""
	if not frappe.db.exists("Company", COMPANY_NAME):
		return {"created": False, "template": TAX_TEMPLATE_NAME, "reason": "company_missing"}

	account = frappe.db.get_value(
		"Account",
		{"account_name": IVA_CREDITO_ACCOUNT_NAME, "company": COMPANY_NAME},
		"name",
	)
	existing = frappe.db.exists("Purchase Taxes and Charges Template", TAX_TEMPLATE_NAME)
	if existing:
		return _align_purchase_chile_tax(existing, account)

	if not account:
		return {
			"created": False,
			"template": TAX_TEMPLATE_NAME,
			"reason": "iva_credito_account_missing",
		}

	template = frappe.get_doc(
		{
			"doctype": "Purchase Taxes and Charges Template",
			"title": TAX_TEMPLATE_TITLE,
			"company": COMPANY_NAME,
			"is_default": 1,
			"taxes": [_purchase_chile_tax_row(account)],
		}
	)
	template.insert(ignore_permissions=True)
	frappe.db.commit()
	return {"created": True, "template": template.name}


def _purchase_chile_tax_row(account):
	return {
		"charge_type": "On Net Total",
		"account_head": account,
		"description": IVA_DESCRIPTION,
		"rate": IVA_RATE,
		"included_in_print_rate": 0,
	}


def _purchase_chile_tax_row_matches(row, account):
	rate = float(row.rate or 0)
	if row.description != IVA_DESCRIPTION or row.included_in_print_rate or rate != float(IVA_RATE):
		return False
	if account and row.account_head != account:
		return False
	return True


def _align_purchase_chile_tax(name, account):
	template = frappe.get_doc("Purchase Taxes and Charges Template", name)
	if template.taxes and _purchase_chile_tax_row_matches(template.taxes[0], account):
		return {"created": False, "template": template.name}
	if not account and not template.taxes:
		return {"created": False, "template": name, "reason": "iva_credito_account_missing"}

	if template.taxes:
		row = template.taxes[0]
		if account:
			row.account_head = account
		row.charge_type = "On Net Total"
		row.description = IVA_DESCRIPTION
		row.rate = IVA_RATE
		row.included_in_print_rate = 0
	else:
		template.append("taxes", _purchase_chile_tax_row(account))

	template.save(ignore_permissions=True)
	frappe.db.commit()
	return {"created": False, "updated": True, "template": template.name}


def ensure_barriofarma_party_types():
	"""Siembra los Party Type del wizard ERPNext.

	El DocType es ``in_create`` y de solo lectura: Desk no puede crearlos (#99).
	Sin ``Supplier`` / ``Payable``, ``get_party_account`` hace ``None.lower()``.
	"""
	created = []
	updated = []

	for party_type, account_type in PARTY_TYPE_SPEC:
		if not frappe.db.exists("Party Type", party_type):
			doc = frappe.get_doc(
				{
					"doctype": "Party Type",
					"party_type": party_type,
					"account_type": account_type,
				}
			)
			doc.insert(ignore_permissions=True)
			created.append(party_type)
			continue

		current = frappe.db.get_value("Party Type", party_type, "account_type")
		if current != account_type:
			frappe.db.set_value("Party Type", party_type, "account_type", account_type)
			updated.append(party_type)

	if created or updated:
		frappe.db.commit()
	return {"created": created, "updated": updated}


def _payable_account_row(account_name, is_group):
	return frappe.db.get_value(
		"Account",
		{
			"account_name": account_name,
			"company": COMPANY_NAME,
			"is_group": is_group,
		},
		["name", "account_type", "root_type", "report_type"],
		as_dict=True,
	)


def ensure_barriofarma_payable_account():
	"""Tipa la cuenta por pagar del plan chileno y el default de Company (#99).

	No pisa un ``default_payable_account`` ya configurado.
	"""
	if not frappe.db.exists("Company", COMPANY_NAME):
		return {"updated": [], "default_set": False, "reason": "company_missing"}

	updated = []
	specs = (
		(PAYABLE_GROUP_ACCOUNT_NAME, 1, None),
		(PAYABLE_ACCOUNT_NAME, 0, "Payable"),
	)
	leaf_name = None

	for account_name, is_group, account_type in specs:
		row = _payable_account_row(account_name, is_group)
		if not row:
			continue
		if not is_group:
			leaf_name = row["name"]
		changes = {}
		if row.get("root_type") != "Liability":
			changes["root_type"] = "Liability"
		if row.get("report_type") != "Balance Sheet":
			changes["report_type"] = "Balance Sheet"
		if account_type and row.get("account_type") != account_type:
			changes["account_type"] = account_type
		if changes:
			frappe.db.set_value("Account", row["name"], changes)
			updated.append(row["name"])

	default_set = False
	current_default = frappe.db.get_value("Company", COMPANY_NAME, "default_payable_account")
	if leaf_name and not current_default:
		frappe.db.set_value(
			"Company",
			COMPANY_NAME,
			{"default_payable_account": leaf_name},
		)
		default_set = True

	if updated or default_set:
		frappe.db.commit()
	return {
		"updated": updated,
		"default_set": default_set,
		"account": leaf_name,
	}


def ensure_barriofarma_operational_records():
	"""Orden: Company, defaults, año fiscal, almacen, listas, cuentas IVA, plantillas."""
	return {
		"company": ensure_barriofarma_company(),
		"global_defaults": ensure_barriofarma_global_defaults(),
		"fiscal_year": ensure_barriofarma_fiscal_year(),
		"warehouse": ensure_barriofarma_warehouse(),
		"price_lists": ensure_barriofarma_price_lists(),
		"party_types": ensure_barriofarma_party_types(),
		"payable_account": ensure_barriofarma_payable_account(),
		"tax_accounts": ensure_barriofarma_tax_accounts(),
		"tax_template": ensure_barriofarma_chile_tax(),
		"purchase_tax_template": ensure_barriofarma_purchase_tax(),
	}
