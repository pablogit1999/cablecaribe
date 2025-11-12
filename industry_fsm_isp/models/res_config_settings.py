# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models
from odoo.osv import expression


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    customer_location_id = fields.Many2one(
        comodel_name='stock.location',
        string='Bodega de clientes',
        help='Bodega donde están los dispositivos instalados',
        related="company_id.customer_location_id",
        readonly=False
    )