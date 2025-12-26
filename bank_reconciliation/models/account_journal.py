# -*- coding: utf-8 -*-

from odoo import models, fields, api, _


class AccountJournal(models.Model):
    _inherit = 'account.journal'

    unidentified_debits_id = fields.Many2one('account.account', string='Débitos no identificados')
    unidentified_deposits_id = fields.Many2one('account.account', string='Depósitos no identificados')
