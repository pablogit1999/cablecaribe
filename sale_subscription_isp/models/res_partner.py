from odoo import fields, models, api


class ResPartner(models.Model):
    _inherit = 'res.partner'

    quintil_flag = fields.Boolean(
        string='Aplicó quintil?',
        required=False)

    quintil_id = fields.Many2one(
        comodel_name='cable.caribe.quintil',
        string='Quintil',)

    subsidy_months = fields.Integer(string="Meses de subsidio")
