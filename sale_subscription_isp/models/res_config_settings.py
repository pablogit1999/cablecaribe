# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models
from odoo.osv import expression


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    days_begin_month_promotion = fields.Integer(
        related="company_id.days_begin_month_promotion", readonly=False
    )