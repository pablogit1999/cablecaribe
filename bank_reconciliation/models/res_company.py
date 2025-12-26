from odoo import api, fields, models, SUPERUSER_ID, _


class ResCompany(models.Model):
    _inherit = "res.company"

    unidentified_debits_id = fields.Many2one('account.account', string='Débitos no identificados')
    unidentified_deposits_id = fields.Many2one('account.account', string='Depósitos no identificados')

