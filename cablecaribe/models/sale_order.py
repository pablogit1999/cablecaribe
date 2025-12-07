from odoo import models, api

class ReportSaleOrderCableCaribe(models.AbstractModel):
    _name = 'report.cablecaribe.sale_order_cable_caribe_document'
    _description = 'Reporte CableCaribe Sale Order'

    def plan_exists(self, doc, line_name):
        plan = self.env['smartolt.plan'].search([('name', '=', line_name)], limit=1)
        return {
            'internet': plan.internet or 0,
            'tv': plan.tv or 0,
            'sop': plan.sop or 0,
            'tax_911': plan.tax_911 or 0,
            'tax_red_cross': plan.tax_red_cross or 0
        }

    @api.model
    def _get_report_values(self, docids, data=None):
        docs = self.env['sale.order'].browse(docids)

        service_map = [
            ('Internet', 'internet'),
            ('TV', 'tv'),
            ('Soporte', 'sop'),
            ('911', 'tax_911'),
            ('Cruz Roja', 'tax_red_cross'),
        ]

        return {
            'doc_ids': docids,
            'doc_model': 'sale.order',
            'docs': docs,
            'service_map': service_map,
            'plan_exists': self.plan_exists,
        }




