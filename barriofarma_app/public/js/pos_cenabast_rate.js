// Al cambiar el lote en el POS, muestra la tarifa de ese lote antes de Pedido.
frappe.ui.form.on("POS Invoice Item", {
	batch_no(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row || !row.item_code || !row.batch_no || frm.doc.is_return) {
			return;
		}
		const batch_no = row.batch_no;
		frappe.call({
			method: "barriofarma_app.barriofarma_app.utils.domain.cenabast.pos_line_rate",
			args: {
				item_code: row.item_code,
				batch_no,
				price_list: frm.doc.selling_price_list || "",
			},
			callback(r) {
				const current = locals[cdt][cdn];
				const rate = r.message && r.message.rate;
				if (!current || current.batch_no !== batch_no || rate == null) {
					return;
				}
				if (
					flt(current.rate) === flt(rate) &&
					flt(current.price_list_rate) === flt(rate) &&
					!flt(current.discount_percentage) &&
					!flt(current.discount_amount)
				) {
					return;
				}
				frappe.model.set_value(cdt, cdn, "discount_percentage", 0)
					.then(() => frappe.model.set_value(cdt, cdn, "discount_amount", 0))
					.then(() => frappe.model.set_value(cdt, cdn, "price_list_rate", rate))
					.then(() => frappe.model.set_value(cdt, cdn, "rate", rate));
			},
		});
	},
});
