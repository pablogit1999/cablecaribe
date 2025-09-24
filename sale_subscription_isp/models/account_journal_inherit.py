from odoo import api, fields, models


class AccountJournal(models.Model):
    _inherit = "account.journal"


    payment_methods_id = fields.Many2one('payment.methods', string="Metodo de Pago", store=True)