from odoo import fields, models, api


class ProductProduct(models.Model):
    _inherit = ["product.product"]

    contract_id = fields.Many2one(
        comodel_name='contract.contract',
        string='Contrato',
        required=False)
