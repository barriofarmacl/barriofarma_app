# -*- coding: utf-8 -*-
# Copyright (c) 2026, Barrio Farma and Contributors
# See license.txt

"""Cantidad comprada a Cenabast y cantidad que sigue en el local, por lote."""

import frappe

from barriofarma_app.barriofarma_app.utils.domain.cenabast import cenabast_balance


def execute(filters=None):
	filters = frappe._dict(filters or {})
	columns = [
		{
			"label": "Producto",
			"fieldname": "item_code",
			"fieldtype": "Link",
			"options": "Item",
			"width": 140,
		},
		{"label": "Nombre", "fieldname": "item_name", "fieldtype": "Data", "width": 220},
		{
			"label": "Almacen",
			"fieldname": "warehouse",
			"fieldtype": "Link",
			"options": "Warehouse",
			"width": 160,
		},
		{
			"label": "Lote",
			"fieldname": "batch_no",
			"fieldtype": "Link",
			"options": "Batch",
			"width": 140,
		},
		{
			"label": "Cantidad recibida",
			"fieldname": "received_qty",
			"fieldtype": "Float",
			"width": 140,
		},
		{
			"label": "Cantidad en el local",
			"fieldname": "on_hand_qty",
			"fieldtype": "Float",
			"width": 150,
		},
		{"label": "Elegible", "fieldname": "eligible", "fieldtype": "Check", "width": 90},
	]
	data = cenabast_balance(item_code=filters.get("item_code"), warehouse=filters.get("warehouse"))
	return columns, data
