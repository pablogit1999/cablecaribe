from odoo import fields, models, api


class AccountPayment(models.Model):
    _inherit = "account.payment"

    @api.model
    def action_post(self):
        res = super(AccountPayment,self).action_post()


        # Buscar las facturas relacionadas con el pago recién creado a través de la reconciliación
        facturas_conciliadas = self.env['account.move.line'].search([
            ('move_id.move_type', 'in', ['out_invoice', 'in_invoice']),
            ('partner_id', '=', self.partner_id.id),
            ('state', '=', 'posted')
        ])

        # Filtrar las facturas que están completamente pagadas (residual == 0)
        facturas_pagadas = facturas_conciliadas.filtered(lambda move: move.amount_total == move.residual)

        # Mostrar las facturas completamente pagadas
        for factura in facturas_pagadas:
            print(factura.name, factura.amount_total)

        for payment in self:
            invoice_id = self.env['account.move'].search([('name','=',payment.ref)])
            if invoice_id:
                sale_orders = invoice.invoice_line_ids.mapped('sale_line_ids.order_id')
                for sale_order in sale_orders:
                    sale_order._create_installation_task()
        return res
