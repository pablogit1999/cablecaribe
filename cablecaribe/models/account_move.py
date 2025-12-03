from odoo import models, fields

class AccountMove(models.Model):
    _inherit = 'account.move'

    zone_id = fields.Many2one(
        'res.partner.zone',
        related='partner_id.zone_id',
        store=True,
        readonly=True,
    )

    neighborhood = fields.Char(
        related='partner_id.neighborhood',
        store=True,
        readonly=True,
    )
