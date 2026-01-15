from odoo import models, fields


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    bank_reference = fields.Char(string='Referencia Bancaria', copy=False)

