from odoo import models, fields


class CashierJournal(models.Model):
    _name = 'cashbox.cashier_journal'
    _description = 'Relación Cajero - Diario de Caja'

    user_id = fields.Many2one(
        comodel_name='res.users',
        string='Cajero',
        required=True,
        unique=True)
    journal_id = fields.Many2one(
        comodel_name='account.journal',
        string='Diario de Caja',
        required=True)
