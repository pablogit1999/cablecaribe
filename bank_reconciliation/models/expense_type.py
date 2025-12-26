from odoo import models, fields


class ExpenseType(models.Model):
    _name = "expense.type"
    _description = 'Tipo de Gasto'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    code = fields.Char('Código', required=True)
    name = fields.Char('Nombre', required=True)
