# -*- encoding: utf-8 -*-

from odoo import models, fields, api, Command, _
from odoo.exceptions import UserError


class CashboxExpenses(models.Model):
    _name = 'cashbox.expenses'

    _description = 'Caja Chica gastos'

    session_id = fields.Many2one('cashbox.session')
    document_number = fields.Char('Número Documento', required=True)
    detail = fields.Char('Detalle', required=True)
    amount = fields.Monetary('Monto', required=True)
    currency_id = fields.Many2one('res.currency', default=lambda self: self.env.company.currency_id )