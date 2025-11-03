# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import UserError
import base64
from io import BytesIO

class MwCashboxSessionReportWizard(models.TransientModel):
    _name = "mw.cashbox.session.report.wizard"
    _description = "Reporte de cierre de caja ISP"

    session_id = fields.Many2one("mw.cashbox.session", required=True, ondelete="cascade")
    export_format = fields.Selection([("pdf","PDF"),("xlsx","XLSX")], default="pdf", required=True)

    def action_export(self):
        self.ensure_one()
        if self.export_format == "pdf":
            return self._export_pdf()
        return self._export_xlsx()

    def _export_pdf(self):
        return self.env.ref("mw_subscription_cashbox_isp.report_cashbox_session").report_action(self.session_id)

    def _export_xlsx(self):
        try:
            import xlsxwriter  # noqa
        except Exception:
            raise UserError(_("El servidor no tiene instalado xlsxwriter. Instálelo para exportar a XLSX."))

        payments = self.session_id.payment_ids.sorted("id")
        output = BytesIO()
        import xlsxwriter
        wb = xlsxwriter.Workbook(output, {"in_memory": True})
        ws = wb.add_worksheet("Cierre ISP")
        headers = ["Cliente","Contrato","Concepto","Producto","Cantidad","Precio","Total","Factura","Pago","FSM/Task","SmartOLT"]
        for c,h in enumerate(headers):
            ws.write(0,c,h)
        row = 1
        for p in payments:
            ws.write(row,0,p.partner_id.display_name or "")
            ws.write(row,1,(p.contract_id.code or p.contract_id.name) if p.contract_id else "")
            ws.write(row,2,dict(p._fields["concept"].selection).get(p.concept,""))
            ws.write(row,3,p.product_id.display_name or "")
            ws.write_number(row,4,p.quantity or 0.0)
            ws.write_number(row,5,p.price_unit or 0.0)
            ws.write_number(row,6,p.amount_total or 0.0)
            ws.write(row,7,p.move_id.name or "")
            ws.write(row,8,p.payment_id.name or "")
            ws.write(row,9,p.fsm_order_ref or "")
            ws.write(row,10,(p.smartolt_response or "")[:200])
            row += 1
        start = row + 2
        ws.write(start,0,"Totales por concepto")
        concepts = {}
        for p in payments:
            concepts[p.concept] = concepts.get(p.concept, 0.0) + (p.amount_total or 0.0)
        r = start + 1
        for key, val in concepts.items():
            ws.write(r,0, key)
            ws.write_number(r,1, val)
            r += 1
        wb.close()
        output.seek(0)
        data = output.read()
        attachment = self.env["ir.attachment"].create({
            "name": f"Cierre_ISP_{self.session_id.name}.xlsx",
            "type": "binary",
            "datas": base64.b64encode(data),
            "res_model": "mw.cashbox.session",
            "res_id": self.session_id.id,
            "mimetype": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        })
        return {
            "type": "ir.actions.act_url",
            "url": f"/web/content/{attachment.id}?download=1",
            "target": "self",
        }
