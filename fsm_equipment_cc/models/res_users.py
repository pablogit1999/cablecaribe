from odoo import models, fields

class ResUsers(models.Model):
    _inherit = 'res.users'

    stock_location_id = fields.Many2one(
        comodel_name='stock.location',
        string='Bodega asignada',
        help='Bodega desde la que el usuario puede tomar productos para FSM'
    )
