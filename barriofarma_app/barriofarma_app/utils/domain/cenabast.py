# -*- coding: utf-8 -*-
# Copyright (c) 2026, Barrio Farma and Contributors
# See license.txt

"""Origen Cenabast por lote y precio fijo de compra y venta.

El check del Item dice que el producto puede entrar al regimen. La cantidad
comprada y la que sigue en el local salen del lote cuyo proveedor es Cenabast.
La venta de ese lote usa Cenabast Venta. La compra a ese proveedor usa
Cenabast Compra. Si falta la lista o el precio, la operacion se rechaza.
"""

import frappe
from frappe import _
from frappe.utils import flt

CENABAST_SUPPLIER = "Cenabast"
CENABAST_COMPRA = "Cenabast Compra"
CENABAST_VENTA = "Cenabast Venta"


class CenabastRuleError(Exception):
	pass


def is_cenabast_supplier(supplier):
	return (supplier or "").strip() == CENABAST_SUPPLIER


def split_origin_qty(entries, origin=CENABAST_SUPPLIER):
	"""Suma (qty origen, qty total) desde pares (proveedor, cantidad)."""
	origin_qty = 0.0
	total = 0.0
	for supplier, qty in entries:
		amount = flt(qty)
		total += amount
		if supplier == origin:
			origin_qty += amount
	return origin_qty, total


def select_item_price(rows, supplier=None):
	"""Prefiere el precio del proveedor, luego el precio sin proveedor."""
	usable = []
	for row in rows or []:
		rate = row.get("price_list_rate")
		if rate is None or rate == "":
			continue
		if flt(rate) <= 0:
			continue
		usable.append(row)
	if supplier:
		for row in usable:
			if row.get("supplier") == supplier:
				return flt(row.get("price_list_rate"))
	for row in usable:
		if not row.get("supplier"):
			return flt(row.get("price_list_rate"))
	if usable:
		return flt(usable[0].get("price_list_rate"))
	return None


def line_batch_nos(row, bundles=None):
	bundles = bundles or {}
	found = []
	batch_no = row.get("batch_no")
	if batch_no:
		found.append(batch_no)
	bundle = row.get("serial_and_batch_bundle")
	for batch in bundles.get(bundle) or []:
		if batch and batch not in found:
			found.append(batch)
	return found


def _write_field(row, field, value):
	"""PurchaseOrderItem no acepta row[field] = value. El atributo si."""
	setattr(row, field, value)


def _assign_rate(row, rate):
	changed = False
	for field in ("rate", "price_list_rate"):
		if flt(row.get(field)) != flt(rate):
			_write_field(row, field, rate)
			changed = True
	# ERPNext guarda price_list_rate - rate como discount_amount cuando la linea
	# venia de otra lista. Con el precio fijo, lista y rate quedan iguales.
	for field in ("discount_percentage", "discount_amount"):
		if flt(row.get(field)):
			_write_field(row, field, 0)
			changed = True
	return changed


def _explicit_sale_discount(row):
	"""Un porcentaje, o un monto que no es la diferencia entre la lista anterior y el rate."""
	if flt(row.get("discount_percentage")):
		return True
	amount = flt(row.get("discount_amount"))
	if not amount:
		return False
	gap = flt(row.get("price_list_rate")) - flt(row.get("rate"))
	return abs(amount - gap) > 0.01


def _reject_discount(row, item_code):
	if _explicit_sale_discount(row):
		raise CenabastRuleError(
			f"El item {item_code} es de origen Cenabast y no admite descuento."
		)


def enforce_purchase_rates(doc, *, item_eligible, list_exists, rate_for_item):
	"""Fija Cenabast Compra en una compra al proveedor Cenabast. No toca devoluciones."""
	if doc.get("is_return") or not is_cenabast_supplier(doc.get("supplier")):
		return False
	changed = doc.get("buying_price_list") != CENABAST_COMPRA
	doc.buying_price_list = CENABAST_COMPRA
	for row in doc.get("items") or []:
		item_code = row.get("item_code")
		if not item_code:
			continue
		if not item_eligible(item_code):
			raise CenabastRuleError(
				f"El item {item_code} no es elegible para Cenabast. "
				f"El proveedor {CENABAST_SUPPLIER} solo recibe productos marcados como elegibles."
			)
		if not list_exists:
			raise CenabastRuleError(f"Falta la lista de precios {CENABAST_COMPRA}.")
		rate = rate_for_item(item_code)
		if rate is None:
			raise CenabastRuleError(
				f"Falta el precio del item {item_code} en la lista {CENABAST_COMPRA}."
			)
		if _assign_rate(row, rate):
			changed = True
	return changed


def receive_cenabast_balance(balance, qty, *, eligible, supplier):
	"""Suma al saldo solo una recepcion Cenabast de un item que hoy es elegible.

	El stock que ya estaba en sala no entra: una recepcion de otro proveedor
	deja el saldo igual. Apagar el check despues no borra lo ya sumado.
	"""
	if not is_cenabast_supplier(supplier):
		return balance
	if not eligible:
		raise CenabastRuleError(
			f"El item no es elegible para Cenabast. "
			f"El proveedor {CENABAST_SUPPLIER} solo recibe productos marcados como elegibles."
		)
	return balance + flt(qty)


def sell_cenabast_balance(balance, qty, *, pharmacy_rate, cenabast_rate):
	"""Reparte una venta sin lote: primero el saldo Cenabast, despues farmacia.

	El check vigente no entra en esta funcion. Las unidades ya recibidas se
	venden a cenabast_rate, que es la lista al momento de la venta.
	"""
	qty = flt(qty)
	cenabast_qty = min(flt(balance), qty)
	pharmacy_qty = qty - cenabast_qty
	slices = []
	if cenabast_qty:
		if cenabast_rate is None:
			raise CenabastRuleError(f"Falta la lista de precios {CENABAST_VENTA}.")
		slices.append({"qty": cenabast_qty, "rate": cenabast_rate, "origin": CENABAST_SUPPLIER})
	if pharmacy_qty:
		slices.append({"qty": pharmacy_qty, "rate": pharmacy_rate, "origin": ""})
	return flt(balance) - cenabast_qty, slices


def quote_pos_line_rate(batch_supplier, pharmacy_rate, cenabast_rate):
	"""Tarifa que el POS debe mostrar al elegir el lote, antes de guardar la factura.

	Un lote Cenabast usa Cenabast Venta. Cualquier otro origen usa la lista de venta
	de la caja. None en la lista de farmacia deja la linea como esta.
	"""
	if is_cenabast_supplier(batch_supplier):
		if cenabast_rate is None:
			raise CenabastRuleError(f"Falta el precio en la lista {CENABAST_VENTA}.")
		return flt(cenabast_rate)
	if pharmacy_rate is None:
		return None
	return flt(pharmacy_rate)


def enforce_sale_rates(
	doc, *, list_exists, rate_for_item, supplier_for_batch, bundles=None, item_eligible=None
):
	"""Fija Cenabast Venta en la linea que despacha un lote Cenabast.

	item_eligible es el check vigente del catalogo. No reclasifica un lote que
	ya entro como Cenabast ni un lote que ya estaba en sala.
	"""
	del item_eligible
	if doc.get("is_return"):
		return False
	changed = False
	for row in doc.get("items") or []:
		item_code = row.get("item_code")
		if not item_code:
			continue
		batches = line_batch_nos(row, bundles)
		if not batches:
			continue
		origins = [supplier_for_batch(batch_no) for batch_no in batches]
		cenabast = [origin == CENABAST_SUPPLIER for origin in origins]
		if not any(cenabast):
			continue
		if not all(cenabast):
			raise CenabastRuleError(
				f"La linea del item {item_code} mezcla un lote Cenabast con otro origen."
			)
		_reject_discount(row, item_code)
		if not list_exists:
			raise CenabastRuleError(f"Falta la lista de precios {CENABAST_VENTA}.")
		rate = rate_for_item(item_code)
		if rate is None:
			raise CenabastRuleError(
				f"Falta el precio del item {item_code} en la lista {CENABAST_VENTA}."
			)
		if _assign_rate(row, rate):
			changed = True
	return changed


def receipt_lines_for_stamp(doc, batch_nos_for_row, item_eligible):
	if doc.get("is_return") or not is_cenabast_supplier(doc.get("supplier")):
		return []
	lines = []
	for row in doc.get("items") or []:
		item_code = row.get("item_code")
		if not item_code:
			continue
		if not item_eligible(item_code):
			raise CenabastRuleError(
				f"El item {item_code} no es elegible para Cenabast. "
				f"El proveedor {CENABAST_SUPPLIER} solo recibe productos marcados como elegibles."
			)
		lines.append((item_code, batch_nos_for_row(row)))
	return lines


def plan_batch_supplier_stamps(item_batches, known_suppliers):
	"""Devuelve los lotes que deben quedar con proveedor Cenabast.

	known_suppliers trae solo lotes que ya existen. Una clave ausente es un lote
	que no se puede marcar. Un proveedor distinto no se pisa.
	"""
	to_set = []
	seen = set()
	for item_code, batch_nos in item_batches:
		if not batch_nos:
			raise CenabastRuleError(
				f"La linea del item {item_code} no tiene lote. "
				"El stock Cenabast se controla por lote."
			)
		for batch_no in batch_nos:
			if batch_no not in known_suppliers:
				raise CenabastRuleError(
					f"El lote {batch_no} no existe y no se puede marcar como Cenabast."
				)
			current = known_suppliers.get(batch_no) or ""
			if current and current != CENABAST_SUPPLIER:
				raise CenabastRuleError(
					f"El lote {batch_no} ya tiene proveedor {current} y la recepcion es de Cenabast. "
					"No se reasigna el origen."
				)
			if current != CENABAST_SUPPLIER and batch_no not in seen:
				seen.add(batch_no)
				to_set.append(batch_no)
	return to_set


def merge_cenabast_balance(received, on_hand, batches):
	"""Une cantidad recibida y existencia por item, almacen y lote."""
	keys = set()
	received_map = {}
	on_hand_map = {}
	for row in received or []:
		key = (row.get("item_code"), row.get("warehouse") or "", row.get("batch_no"))
		if not key[2]:
			continue
		received_map[key] = received_map.get(key, 0.0) + flt(row.get("qty"))
		keys.add(key)
	for row in on_hand or []:
		key = (row.get("item_code"), row.get("warehouse") or "", row.get("batch_no"))
		if not key[2]:
			continue
		on_hand_map[key] = on_hand_map.get(key, 0.0) + flt(row.get("qty"))
		keys.add(key)
	known = {(row.get("item_code"), row.get("batch_no")) for row in batches or [] if row.get("batch_no")}
	covered = {(item_code, batch_no) for item_code, _warehouse, batch_no in keys}
	for item_code, batch_no in known - covered:
		keys.add((item_code, "", batch_no))
	rows = []
	for item_code, warehouse, batch_no in sorted(keys):
		rows.append(
			{
				"item_code": item_code,
				"warehouse": warehouse,
				"batch_no": batch_no,
				"received_qty": received_map.get((item_code, warehouse, batch_no), 0.0),
				"on_hand_qty": on_hand_map.get((item_code, warehouse, batch_no), 0.0),
			}
		)
	return rows


def prefer_bundle_qty(bundle_rows, sle_rows):
	"""La cantidad del bundle manda cuando el mismo lote ya esta ahi."""
	merged = {}
	for row in sle_rows or []:
		key = (row.get("item_code"), row.get("warehouse") or "", row.get("batch_no"))
		merged[key] = row
	for row in bundle_rows or []:
		key = (row.get("item_code"), row.get("warehouse") or "", row.get("batch_no"))
		merged[key] = row
	return list(merged.values())


def enforce_cenabast_purchase_price(doc, method=None):
	if doc.get("is_return") or not is_cenabast_supplier(doc.get("supplier")):
		return
	item_codes = [row.get("item_code") for row in (doc.get("items") or []) if row.get("item_code")]
	eligible = _eligible_map(item_codes)
	list_exists, rates = _price_map(item_codes, CENABAST_COMPRA, supplier=doc.get("supplier"))
	try:
		changed = enforce_purchase_rates(
			doc,
			item_eligible=lambda code: eligible.get(code, False),
			list_exists=list_exists,
			rate_for_item=lambda code: rates.get(code),
		)
	except CenabastRuleError as exc:
		frappe.throw(str(exc), title=_("Cenabast"))
	if changed:
		_recalculate(doc)


@frappe.whitelist()
def pos_line_rate(item_code, batch_no, price_list=None):
	"""Tarifa de una linea de POS segun el lote. La usa el carro al cambiar el lote."""
	if not item_code or not batch_no:
		return {"rate": None, "cenabast": 0}
	if not frappe.db.exists("Batch", batch_no):
		frappe.throw(_("El lote {0} no existe.").format(batch_no), title=_("Cenabast"))
	supplier = frappe.db.get_value("Batch", batch_no, "supplier")
	selling_list = price_list or frappe.db.get_single_value("Selling Settings", "selling_price_list")
	pharmacy = {}
	if selling_list:
		_exists, pharmacy = _price_map([item_code], selling_list)
	list_exists, cenabast = _price_map([item_code], CENABAST_VENTA)
	try:
		rate = quote_pos_line_rate(
			supplier,
			pharmacy.get(item_code),
			cenabast.get(item_code) if list_exists else None,
		)
	except CenabastRuleError as exc:
		frappe.throw(str(exc), title=_("Cenabast"))
	return {"rate": rate, "cenabast": 1 if is_cenabast_supplier(supplier) else 0}


def enforce_cenabast_sale_price(doc, method=None):
	if doc.get("is_return"):
		return
	rows = list(doc.get("items") or [])
	bundles = _bundle_batches(
		[row.get("serial_and_batch_bundle") for row in rows if row.get("serial_and_batch_bundle")]
	)
	batch_nos = []
	for row in rows:
		batch_nos.extend(line_batch_nos(row, bundles))
	suppliers = _batch_suppliers(batch_nos)
	if not any(suppliers.get(batch_no) == CENABAST_SUPPLIER for batch_no in batch_nos):
		return
	item_codes = [row.get("item_code") for row in rows if row.get("item_code")]
	list_exists, rates = _price_map(item_codes, CENABAST_VENTA)
	try:
		changed = enforce_sale_rates(
			doc,
			list_exists=list_exists,
			rate_for_item=lambda code: rates.get(code),
			supplier_for_batch=lambda batch_no: suppliers.get(batch_no),
			bundles=bundles,
		)
	except CenabastRuleError as exc:
		frappe.throw(str(exc), title=_("Cenabast"))
	if changed:
		_recalculate(doc)


def stamp_cenabast_batches(doc, method=None):
	if doc.get("is_return") or not is_cenabast_supplier(doc.get("supplier")):
		return
	rows = list(doc.get("items") or [])
	bundles = _bundle_batches(
		[row.get("serial_and_batch_bundle") for row in rows if row.get("serial_and_batch_bundle")]
	)
	item_codes = [row.get("item_code") for row in rows if row.get("item_code")]
	eligible = _eligible_map(item_codes)
	try:
		lines = receipt_lines_for_stamp(
			doc,
			lambda row: line_batch_nos(row, bundles),
			lambda code: eligible.get(code, False),
		)
		batch_nos = [batch_no for _item, batches in lines for batch_no in batches]
		known = _batch_suppliers(batch_nos)
		to_set = plan_batch_supplier_stamps(lines, known)
	except CenabastRuleError as exc:
		frappe.throw(str(exc), title=_("Cenabast"))
	for batch_no in to_set:
		frappe.db.set_value("Batch", batch_no, "supplier", CENABAST_SUPPLIER, update_modified=False)


def ensure_cenabast_price_lists():
	"""Crea las dos listas si no existen. No carga precios de Item."""
	currency = _company_currency()
	created = []
	for name, buying, selling in (
		(CENABAST_COMPRA, 1, 0),
		(CENABAST_VENTA, 0, 1),
	):
		if frappe.db.exists("Price List", name):
			continue
		frappe.get_doc(
			{
				"doctype": "Price List",
				"price_list_name": name,
				"currency": currency,
				"buying": buying,
				"selling": selling,
				"enabled": 1,
			}
		).insert(ignore_permissions=True)
		created.append(name)
	return created


def cenabast_balance(item_code=None, warehouse=None):
	"""Cantidad recibida y existencia de lotes con proveedor Cenabast."""
	supplier = CENABAST_SUPPLIER
	received = frappe.db.sql(
		"""
		SELECT
			pri.item_code AS item_code,
			IFNULL(NULLIF(pri.warehouse, ''), IFNULL(pr.set_warehouse, '')) AS warehouse,
			CASE
				WHEN IFNULL(sbbe.batch_no, '') != '' THEN sbbe.batch_no
				ELSE pri.batch_no
			END AS batch_no,
			SUM(IFNULL(sbbe.qty, pri.qty)) AS qty
		FROM `tabPurchase Receipt Item` pri
		INNER JOIN `tabPurchase Receipt` pr ON pr.name = pri.parent
		LEFT JOIN `tabSerial and Batch Entry` sbbe
			ON sbbe.parent = pri.serial_and_batch_bundle
			AND IFNULL(sbbe.batch_no, '') != ''
		WHERE pr.docstatus = 1
			AND pr.supplier = %(supplier)s
			AND (%(item_code)s = '' OR pri.item_code = %(item_code)s)
		GROUP BY item_code, warehouse, batch_no
		HAVING IFNULL(batch_no, '') != ''
			AND (%(warehouse)s = '' OR warehouse = %(warehouse)s)
		""",
		{"supplier": supplier, "item_code": item_code or "", "warehouse": warehouse or ""},
		as_dict=True,
	)
	bundle_rows = frappe.db.sql(
		"""
		SELECT
			b.item AS item_code,
			IFNULL(sbb.warehouse, '') AS warehouse,
			sbbe.batch_no AS batch_no,
			SUM(sbbe.qty) AS qty
		FROM `tabSerial and Batch Entry` sbbe
		INNER JOIN `tabSerial and Batch Bundle` sbb ON sbbe.parent = sbb.name
		INNER JOIN `tabBatch` b ON sbbe.batch_no = b.name
		WHERE sbb.docstatus = 1
			AND b.supplier = %(supplier)s
			AND IFNULL(sbbe.batch_no, '') != ''
			AND (%(item_code)s = '' OR b.item = %(item_code)s)
			AND (%(warehouse)s = '' OR sbb.warehouse = %(warehouse)s)
		GROUP BY b.item, sbb.warehouse, sbbe.batch_no
		""",
		{"supplier": supplier, "item_code": item_code or "", "warehouse": warehouse or ""},
		as_dict=True,
	)
	sle_rows = frappe.db.sql(
		"""
		SELECT
			sle.item_code AS item_code,
			IFNULL(sle.warehouse, '') AS warehouse,
			sle.batch_no AS batch_no,
			SUM(sle.actual_qty) AS qty
		FROM `tabStock Ledger Entry` sle
		INNER JOIN `tabBatch` b ON sle.batch_no = b.name
		WHERE sle.is_cancelled = 0
			AND b.supplier = %(supplier)s
			AND IFNULL(sle.batch_no, '') != ''
			AND (%(item_code)s = '' OR sle.item_code = %(item_code)s)
			AND (%(warehouse)s = '' OR sle.warehouse = %(warehouse)s)
		GROUP BY sle.item_code, sle.warehouse, sle.batch_no
		""",
		{"supplier": supplier, "item_code": item_code or "", "warehouse": warehouse or ""},
		as_dict=True,
	)
	batches = frappe.db.sql(
		"""
		SELECT name AS batch_no, item AS item_code
		FROM `tabBatch`
		WHERE supplier = %(supplier)s
			AND (%(item_code)s = '' OR item = %(item_code)s)
		""",
		{"supplier": supplier, "item_code": item_code or ""},
		as_dict=True,
	)
	rows = merge_cenabast_balance(received, prefer_bundle_qty(bundle_rows, sle_rows), batches)
	if warehouse:
		rows = [row for row in rows if row["warehouse"] == warehouse]
	_attach_item_labels(rows)
	return rows


def _attach_item_labels(rows):
	codes = sorted({row["item_code"] for row in rows if row.get("item_code")})
	if not codes:
		return rows
	meta = {
		row.name: row
		for row in frappe.get_all(
			"Item",
			filters={"name": ("in", codes)},
			fields=["name", "item_name", "custom_is_cenabast_eligible"],
		)
	}
	for row in rows:
		item = meta.get(row["item_code"])
		row["item_name"] = item.item_name if item else row["item_code"]
		row["eligible"] = 1 if item and item.custom_is_cenabast_eligible else 0
	return rows


def _recalculate(doc):
	if hasattr(doc, "calculate_taxes_and_totals"):
		doc.calculate_taxes_and_totals()


def _company_currency():
	company = frappe.defaults.get_global_default("company")
	if company:
		currency = frappe.db.get_value("Company", company, "default_currency")
		if currency:
			return currency
	return "CLP"


def _eligible_map(item_codes):
	if not item_codes:
		return {}
	rows = frappe.get_all(
		"Item",
		filters={"name": ("in", item_codes)},
		fields=["name", "custom_is_cenabast_eligible"],
	)
	return {row.name: bool(row.custom_is_cenabast_eligible) for row in rows}


def _price_map(item_codes, price_list, supplier=None):
	if not frappe.db.exists("Price List", price_list):
		return False, {}
	if not item_codes:
		return True, {}
	rows = frappe.get_all(
		"Item Price",
		filters={"price_list": price_list, "item_code": ("in", item_codes)},
		fields=["item_code", "price_list_rate", "supplier"],
	)
	grouped = {}
	for row in rows:
		grouped.setdefault(row.item_code, []).append(row)
	return True, {code: select_item_price(grouped.get(code) or [], supplier) for code in item_codes}


def _bundle_batches(bundle_names):
	names = [name for name in bundle_names if name]
	if not names:
		return {}
	rows = frappe.get_all(
		"Serial and Batch Entry",
		filters={"parent": ("in", names)},
		fields=["parent", "batch_no"],
	)
	grouped = {}
	for row in rows:
		if not row.batch_no:
			continue
		bucket = grouped.setdefault(row.parent, [])
		if row.batch_no not in bucket:
			bucket.append(row.batch_no)
	return grouped


def _batch_suppliers(batch_nos):
	names = [name for name in batch_nos if name]
	if not names:
		return {}
	rows = frappe.get_all("Batch", filters={"name": ("in", names)}, fields=["name", "supplier"])
	return {row.name: row.supplier for row in rows}
