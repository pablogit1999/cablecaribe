from odoo import models, fields

class CashierJournal(models.Model):
    _name = 'cashbox.cashier_journal'
    _description = 'Relación Cajero - Diario de Caja'

    user_id = fields.Many2one('res.users', string='Cajero', required=True, unique=True)
    journal_id = fields.Many2one('account.journal', string='Diario de Caja', required=True)
