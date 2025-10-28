from odoo import models, fields


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    cashbox_session_id = fields.Many2one('cashbox.session', string="Sesión de Caja")
    contract = fields.Char(string="Contrato")
