# -*- coding: utf-8 -*-

from odoo import models, fields, api, _


class Journal(models.Model):
    _inherit = 'account.journal'

    use_in_cashbox = fields.Boolean("Usar en caja")
    is_tc = fields.Boolean("Es TC")
    is_check =  fields.Boolean("Es cheque")
    is_bank_transfer = fields.Boolean("Es Transferencia bancaria")
