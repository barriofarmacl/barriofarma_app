// Copyright (c) 2026, Barrio Farma and Contributors
// For license information, please see license.txt

frappe.query_reports["Cenabast Stock"] = {
	filters: [
		{
			fieldname: "item_code",
			label: __("Producto"),
			fieldtype: "Link",
			options: "Item",
		},
		{
			fieldname: "warehouse",
			label: __("Almacen"),
			fieldtype: "Link",
			options: "Warehouse",
		},
	],
};
