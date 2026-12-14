# -*- coding: utf-8 -*-
# Copyright (c) 2026, Barrio Farma and Contributors
# See license.txt

"""API POS para mostrar distribución de stock por estante."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import flt
from erpnext.accounts.doctype.pos_invoice.pos_invoice import get_stock_availability


def _get_warehouse_qty(item_code: str, warehouse: str) -> float:
	try:
		pos_availability = get_stock_availability(item_code=item_code, warehouse=warehouse)
		return float(pos_availability[0] or 0)
	except Exception:
		return float(
			frappe.db.get_value("Bin", {"item_code": item_code, "warehouse": warehouse}, "actual_qty") or 0
		)


def _get_configured_shelves(item_code: str, warehouse: str) -> list[dict]:
	return frappe.db.sql(
		"""
		SELECT
			isl.shelf,
			s.shelf_name,
			COALESCE(isl.quantity, 0) AS qty,
			COALESCE(isl.preferred_location, 0) AS preferred_location
		FROM `tabItem Shelf Location` isl
		INNER JOIN `tabShelf` s ON s.name = isl.shelf
		WHERE isl.parent = %(item_code)s
			AND s.warehouse = %(warehouse)s
			AND COALESCE(s.disabled, 0) = 0
		ORDER BY COALESCE(isl.preferred_location, 0) DESC, s.shelf_name ASC
		""",
		{"item_code": item_code, "warehouse": warehouse},
		as_dict=True,
	)


def _get_movement_qty_by_shelf(item_code: str, warehouse: str) -> dict[str, float]:
	rows = frappe.db.sql(
		"""
		SELECT t.shelf, SUM(t.delta_qty) AS qty
		FROM (
			SELECT
				sm.shelf AS shelf,
				CASE
					WHEN sm.movement_type = 'Recepción' THEN sm.quantity
					WHEN sm.movement_type = 'Transferencia' THEN -sm.quantity
					WHEN sm.movement_type IN ('Venta', 'Ajuste') THEN -sm.quantity
					ELSE 0
				END AS delta_qty
			FROM `tabShelf Movement` sm
			INNER JOIN `tabShelf` s ON s.name = sm.shelf
			WHERE sm.item = %(item_code)s
				AND s.warehouse = %(warehouse)s
				AND sm.docstatus = 1

			UNION ALL

			SELECT
				sm.to_shelf AS shelf,
				sm.quantity AS delta_qty
			FROM `tabShelf Movement` sm
			INNER JOIN `tabShelf` s_to ON s_to.name = sm.to_shelf
			WHERE sm.item = %(item_code)s
				AND sm.movement_type = 'Transferencia'
				AND sm.to_shelf IS NOT NULL
				AND s_to.warehouse = %(warehouse)s
				AND sm.docstatus = 1
		) t
		WHERE t.shelf IS NOT NULL
		GROUP BY t.shelf
		""",
		{"item_code": item_code, "warehouse": warehouse},
		as_dict=True,
	)
	return {r.get("shelf"): float(r.get("qty") or 0) for r in rows}


def _merge_shelf_rows(
	configured: list[dict],
	movement_qty_by_shelf: dict[str, float],
	warehouse: str,
) -> list[dict]:
	merged: dict[str, dict] = {}

	for row in configured:
		shelf = row.get("shelf")
		if not shelf:
			continue
		merged[shelf] = {
			"shelf": shelf,
			"shelf_name": row.get("shelf_name") or shelf,
			"qty": float(row.get("qty") or 0),
			"preferred_location": int(row.get("preferred_location") or 0),
		}

	for shelf_id, movement_qty in movement_qty_by_shelf.items():
		if shelf_id in merged or movement_qty <= 0:
			continue
		meta = frappe.db.get_value(
			"Shelf",
			shelf_id,
			["shelf_name", "warehouse", "disabled"],
			as_dict=True,
		)
		if not meta or meta.get("warehouse") != warehouse or meta.get("disabled"):
			continue
		merged[shelf_id] = {
			"shelf": shelf_id,
			"shelf_name": meta.get("shelf_name") or shelf_id,
			"qty": 0,
			"preferred_location": 0,
		}

	return sorted(
		merged.values(),
		key=lambda r: (-r.get("preferred_location", 0), (r.get("shelf_name") or r.get("shelf") or "")),
	)


def batch_filter_for_item(has_batch_no, batch_no) -> str:
	"""El lote solo filtra el estante cuando el producto maneja lote."""
	if not has_batch_no:
		return ""
	return (batch_no or "").strip()


def batch_qty_by_shelf(events: list[dict]) -> dict[tuple[str, str], float]:
	"""Saldo por estante y lote.

	`in` entra a un estante. `move` sale del origen y entra al destino.
	`out` descuenta el lote del estante que todavia lo tiene. El movimiento
	de venta no guarda el lote, asi que no se usa su estante.
	"""
	balances: dict[tuple[str, str], float] = {}

	def add(shelf: str | None, batch: str | None, qty: float) -> None:
		if not shelf or not batch or not qty:
			return
		key = (shelf, batch)
		balances[key] = flt(balances.get(key, 0) + qty)

	for event in events or []:
		batch = event.get("batch")
		qty = flt(event.get("qty"))
		if not batch or qty <= 0:
			continue
		op = event.get("op")
		if op == "in":
			add(event.get("shelf"), batch, qty)
		elif op == "move":
			add(event.get("from_shelf"), batch, -qty)
			add(event.get("to_shelf"), batch, qty)
		elif op == "out":
			holders = sorted(
				(
					(shelf, held)
					for (shelf, held_batch), held in balances.items()
					if held_batch == batch and held > 0
				),
				key=lambda pair: (-pair[1], pair[0]),
			)
			left = qty
			for shelf, held in holders:
				if left <= 0:
					break
				take = min(held, left)
				balances[(shelf, batch)] = held - take
				left -= take

	return {key: qty for key, qty in balances.items() if qty > 0.0001}


def _batch_expr(alias: str) -> str:
	return f"""COALESCE(
		NULLIF({alias}.batch_no, ''),
		(
			SELECT sbbe.batch_no
			FROM `tabSerial and Batch Entry` sbbe
			WHERE sbbe.parent = {alias}.serial_and_batch_bundle
				AND IFNULL(sbbe.batch_no, '') != ''
			ORDER BY sbbe.idx
			LIMIT 1
		)
	)"""


def _batch_shelf_events(item_code: str) -> list[dict]:
	batch_pri = _batch_expr("pri")
	batch_sed = _batch_expr("sed")
	receipts = frappe.db.sql(
		f"""
		SELECT pri.custom_to_shelf AS shelf, {batch_pri} AS batch, pri.qty AS qty,
			pr.posting_date AS posting_date, pr.posting_time AS posting_time, pri.creation AS creation
		FROM `tabPurchase Receipt Item` pri
		INNER JOIN `tabPurchase Receipt` pr ON pr.name = pri.parent
		WHERE pr.docstatus = 1 AND pri.item_code = %(item_code)s
			AND IFNULL(pri.custom_to_shelf, '') != ''
		""",
		{"item_code": item_code},
		as_dict=True,
	)
	transfers = frappe.db.sql(
		f"""
		SELECT sed.custom_from_shelf AS from_shelf, sed.custom_to_shelf AS to_shelf,
			{batch_sed} AS batch, sed.qty AS qty,
			se.posting_date AS posting_date, se.posting_time AS posting_time, sed.creation AS creation
		FROM `tabStock Entry Detail` sed
		INNER JOIN `tabStock Entry` se ON se.name = sed.parent
		WHERE se.docstatus = 1 AND sed.item_code = %(item_code)s
			AND (
				IFNULL(sed.custom_from_shelf, '') != ''
				OR IFNULL(sed.custom_to_shelf, '') != ''
			)
		""",
		{"item_code": item_code},
		as_dict=True,
	)
	sales = frappe.db.sql(
		"""
		SELECT i.batch_no AS batch, i.qty AS qty,
			p.posting_date AS posting_date, p.posting_time AS posting_time, i.creation AS creation
		FROM `tabPOS Invoice Item` i
		INNER JOIN `tabPOS Invoice` p ON p.name = i.parent
		WHERE p.docstatus = 1 AND i.item_code = %(item_code)s
			AND IFNULL(i.batch_no, '') != ''
		UNION ALL
		SELECT i.batch_no AS batch, i.qty AS qty,
			s.posting_date AS posting_date, s.posting_time AS posting_time, i.creation AS creation
		FROM `tabSales Invoice Item` i
		INNER JOIN `tabSales Invoice` s ON s.name = i.parent
		WHERE s.docstatus = 1 AND i.item_code = %(item_code)s
			AND IFNULL(i.batch_no, '') != ''
			AND IFNULL(s.is_pos, 0) = 0
		""",
		{"item_code": item_code},
		as_dict=True,
	)
	events = []
	for row in receipts:
		events.append(
			{
				"op": "in",
				"shelf": row.shelf,
				"batch": row.batch,
				"qty": row.qty,
				"sort": (str(row.posting_date or ""), str(row.posting_time or ""), str(row.creation or "")),
			}
		)
	for row in transfers:
		if row.from_shelf and row.to_shelf:
			op = "move"
		elif row.to_shelf:
			op = "in"
		else:
			op = "out"
		events.append(
			{
				"op": op,
				"shelf": row.to_shelf or row.from_shelf,
				"from_shelf": row.from_shelf,
				"to_shelf": row.to_shelf,
				"batch": row.batch,
				"qty": row.qty,
				"sort": (str(row.posting_date or ""), str(row.posting_time or ""), str(row.creation or "")),
			}
		)
	for row in sales:
		events.append(
			{
				"op": "out",
				"batch": row.batch,
				"qty": row.qty,
				"sort": (str(row.posting_date or ""), str(row.posting_time or ""), str(row.creation or "")),
			}
		)
	events.sort(key=lambda event: event["sort"])
	return events


def _summary_for_batch(item_code: str, warehouse: str, batch_no: str, warehouse_qty: float) -> dict:
	balances = batch_qty_by_shelf(_batch_shelf_events(item_code))
	rows = []
	for (shelf, batch), qty in balances.items():
		if batch != batch_no or qty <= 0:
			continue
		meta = frappe.db.get_value(
			"Shelf", shelf, ["shelf_name", "warehouse", "disabled"], as_dict=True
		)
		if not meta or meta.warehouse != warehouse or meta.disabled:
			continue
		label = (meta.shelf_name or shelf).strip()
		rows.append({"shelf": shelf, "shelf_name": label, "qty": qty, "preferred_location": 0})
	rows.sort(key=lambda row: row["shelf_name"])
	summary = " | ".join(f"{row['shelf_name']}: {row['qty']:g}" for row in rows)
	if not summary:
		summary = _("Sin estante para este lote")
	return {"summary": summary, "shelves": rows, "warehouse_qty": warehouse_qty}


@frappe.whitelist()
def get_item_shelf_summary(item_code: str, warehouse: str, batch_no: str | None = None) -> dict:
	"""Retorna estantes del item para un warehouse (configuración + movimientos)."""
	item_code = (item_code or "").strip()
	warehouse = (warehouse or "").strip()

	if not item_code or not warehouse:
		return {"summary": "", "shelves": [], "warehouse_qty": 0}

	warehouse_qty = _get_warehouse_qty(item_code, warehouse)
	has_batch_no = frappe.db.get_value("Item", item_code, "has_batch_no")
	batch_no = batch_filter_for_item(has_batch_no, batch_no)
	if batch_no:
		return _summary_for_batch(item_code, warehouse, batch_no, warehouse_qty)
	configured = _get_configured_shelves(item_code, warehouse)
	movement_qty_by_shelf = _get_movement_qty_by_shelf(item_code, warehouse)
	shelves = _merge_shelf_rows(configured, movement_qty_by_shelf, warehouse)

	parts: list[str] = []
	only_one_shelf = len(shelves) == 1
	positive_shelves = []

	for row in shelves:
		label = (row.get("shelf_name") or row.get("shelf") or "").strip()
		configured_qty = float(row.get("qty") or 0)
		movement_qty = movement_qty_by_shelf.get(row.get("shelf"))

		if only_one_shelf:
			display_qty = float(warehouse_qty or 0)
		elif movement_qty is not None:
			display_qty = movement_qty
		elif configured_qty > 0:
			display_qty = configured_qty
		else:
			display_qty = configured_qty

		row["qty"] = display_qty
		if not label:
			continue
		if display_qty <= 0 and not only_one_shelf:
			continue
		positive_shelves.append(row)
		parts.append(f"{label}: {display_qty:g}")

	summary = " | ".join(parts)
	if not summary and positive_shelves:
		summary = _("Estantes configurados sin cantidad por estante")

	return {
		"summary": summary,
		"shelves": positive_shelves or shelves,
		"warehouse_qty": warehouse_qty,
	}
