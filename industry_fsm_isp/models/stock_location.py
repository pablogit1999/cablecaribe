from odoo import fields, models, api

class StockLocation(models.Model):
    _inherit = 'stock.location'

    user_id = fields.Many2one('res.users', string="Responsable")
