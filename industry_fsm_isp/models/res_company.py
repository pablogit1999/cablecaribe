# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import fields, models, _


class ResCompany(models.Model):
    _name = 'res.company'
    _inherit = 'res.company'

    customer_location_id = fields.Many2one(
        comodel_name='stock.location',
        string='Bodega de clientes',
        help='Bodega donde están los dispositivos instalados'
    )
