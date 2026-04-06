import re

from odoo import api, models, fields


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    additional_service = fields.Boolean('Servicio Adicional')
    is_recurring_additional_service = fields.Boolean('Servicio Adicional Recurrente')
    include_911_tax = fields.Boolean('Aplica Impuesto 911')
    include_red_cross_tax = fields.Boolean('Aplica Cruz Roja')


