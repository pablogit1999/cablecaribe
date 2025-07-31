# -*- coding: utf-8 -*-
# Part of BrowseInfo. See LICENSE file for full copyright and licensing details.

from odoo import models, fields
class PosSession(models.Model):
    _inherit = "pos.session"

    def _loader_params_account_tax(self):
        res = super()._loader_params_account_tax()
        res["search_params"]["fields"] += ["type_tax_use"]
        return res

class PosConfig(models.Model):
    _inherit = 'pos.config'

    modify_taxes_line = fields.Boolean(string="Modify Taxes Of Lines")
    taxes_ids = fields.Many2many('account.tax', domain="[('type_tax_use', '=', 'sale')]", string="List Taxes")

# vim:expandtab:smartindent:tabstop=4:softtabstop=4:shiftwidth=4: