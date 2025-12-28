from odoo import fields, models, api


class ResPartner(models.Model):
    _inherit = 'res.partner'

    quintil_flag = fields.Boolean(
        string='Aplicó quintil?',
        required=False)

    quintil_id = fields.Many2one(
        comodel_name='cable.caribe.quintil',
        string='Quintil',)

    subsidy_months = fields.Integer(string="Meses de subsidio", tracking=True)
    subsidy_months_old = fields.Integer(string="Meses de subsidio anterior", tracking=True)
    total_subsidy_months = fields.Integer(string="Total de meses subsidio", compute='compute_total_subsidy_months',
                                          help="Anterior y nuevo", tracking=True)

    @api.depends('subsidy_months', 'subsidy_months_old')
    def compute_total_subsidy_months(self):
        for partner in self:
            partner.total_subsidy_months = partner.subsidy_months + partner.subsidy_months_old


