from odoo import models, fields


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    cashbox_session_id = fields.Many2one('cashbox.session', string="Sesión de Caja")

    def print_ticket(self):
        return self.env.ref('sale_subscription_cashbox.action_ticket_caja_report_payment').report_action(self)
