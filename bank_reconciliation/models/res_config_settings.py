# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import fields, models


class ResConfigSettings(models.TransientModel):

    _inherit = 'res.config.settings'

    unidentified_debits_id = fields.Many2one('account.account', string='Débitos no identificados',
                                             related='company_id.unidentified_debits_id', readonly=False)
    unidentified_deposits_id = fields.Many2one('account.account', string='Depósitos no identificados',
                                               related='company_id.unidentified_deposits_id', readonly=False)