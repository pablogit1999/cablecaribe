from odoo import fields, models, api


class AccountMove(models.Model):
    _inherit = "account.move"

    @api.constrains('payment_state')
    def _installation_task(self):
        for move in self:
            if move.payment_state == 'paid':
                sale_orders = move.invoice_line_ids.mapped('sale_line_ids.order_id')
                for sale_order in sale_orders:
                    sale_order._create_installation_task()