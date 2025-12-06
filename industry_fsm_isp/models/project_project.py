# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import fields, models, api, _
from odoo.osv import expression


class Project(models.Model):
    _inherit = "project.project"

    out_picking_type_id = fields.Many2one('stock.picking.type', string='Tipo de egreso materiales')
    client_picking_type_id = fields.Many2one('stock.picking.type', string='Tipo de transferencia de Onu')
    internal_return_picking_type_id = fields.Many2one('stock.picking.type', string="Tipo de devolución interna")
