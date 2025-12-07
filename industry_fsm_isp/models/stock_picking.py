from odoo import fields, models, api
from odoo.exceptions import AccessError


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    project_task_id = fields.Many2one('project.task', string='Servicio Externo')
