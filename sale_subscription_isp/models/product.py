import re

from odoo import api, models, fields


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    additional_service = fields.Boolean('Servicio Adicional')


