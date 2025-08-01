from odoo import fields, models


class NewModule(models.Model):
    _inherit = 'product.template'

    is_onu = fields.Boolean(
        string='es ONU?')
    onu_details = fields.Char(
        string='Detalle')

