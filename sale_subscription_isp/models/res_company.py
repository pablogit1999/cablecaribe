# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import fields, models, _


class ResCompany(models.Model):
    _name = 'res.company'
    _inherit = 'res.company'

    days_begin_month_promotion = fields.Integer(
        'Días de promoción inicio mes'
    )
