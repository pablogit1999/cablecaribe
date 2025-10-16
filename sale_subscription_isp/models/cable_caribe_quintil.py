# Copyright 2025 Manexware S.A.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import fields, models


class CableCaribeQuintil(models.Model):
    _name = "cable.caribe.quintil"
    _inherit = ['mail.thread']
    _description = "Cable Caribe Quintil"

    name = fields.Char(string='Quintil')
    amount = fields.Float(
        string='Monto',
        required=False)
