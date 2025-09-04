from odoo import fields, models, api


class AccountPayment(models.Model):
    _inherit = "account.payment"

    @api.model
    def action_post(self):
        res = super().action_post()
        for payment in self:
            if payment.is_reconciled:
                if payment.move_type == 'out_invoice' and payment.payment_state == 'paid':
                    if payment.move_id.invoice_origin:
                        subscription = self.env['sale.order'].search([('name','=',payment.move_id.invoice_origin)],
                                                                 limit=1)  # Selecciona un proyecto cualquiera (puedes cambiar esto)
                        if not subscription:
                            return
                        subscription._create_installation_task()
                    else:
                        return
