from odoo import fields, models, api

class StockLot(models.Model):
    _inherit = 'stock.lot'

    subscription_id = fields.Many2one('sale.order', string="Contrato")
