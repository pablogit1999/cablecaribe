# Copyright 2025 Manexware S.A.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import fields, models
from odoo.addons.smartolt_connector.models.connection import ConnectionSmartoltApi

class CableCaribePlan(models.Model):
    _name = "cc.isp.plan"
    _inherit = ['mail.thread']
    _description = "Cable Caribe Plan"

    name = fields.Char(string='Nombre')
    smartolt_id_up = fields.Integer(string='ID up')
    smartolt_id_down = fields.Integer(string='ID down')
    direction_up = fields.Char(string='Dirección Up')
    direction_down = fields.Char(string='Dirección Down')
    speed_up = fields.Char(string='Velocidad Up')
    speed_down = fields.Char(string='Velocidad Down')
    plan_type = fields.Selection(
        string='Tipo',
        selection=[('internet', 'Internet'),
                   ('duo', 'Internet + CATV'),
                   ('tv', 'CATV'), ],
        default='internet',
        required=False, )

    amount = fields.Float(
        string='Monto',
        required=False)
    amount_duo = fields.Float(
        string='Monto DUO',
        required=False)
    tv_percent = fields.Float(
        string='% TV',
        required=False)
    sop_percent = fields.Float(
        string='% SOP',
        required=False)
    internet_percent = fields.Float(
        string='% Internet',
        required=False)
    tv_percent_duo = fields.Float(
        string='% TV DUO',
        required=False)
    sop_percent_duo = fields.Float(
        string='% SOP DUO',
        required=False)
    internet_percent_duo = fields.Float(
        string='% Internet DUO',
        required=False)

    def action_get_profiles(self):
        conn =  ConnectionSmartoltApi(self.env.company.smartolt_url, self.env.company.smartolt_api_key)
        json_data = conn.get_speed_profiles()
        data = json_data['data']['response']
        for plan in data:
            if plan['type'] == 'iptv':
                plan['type'] = 'tv'
            plan_id = self.env['cc.isp.plan'].search([('name', '=',f"Plan {plan['name']}")], limit=1)

            vals = {
                'name': f"Plan {plan['name']}",
                'plan_type': plan['type'],
            }
            if plan['direction'] == 'download':
                vals.update({
                    'direction_down': plan['direction'],
                    'speed_down': plan['speed'],
                    'smartolt_id_down': plan['id'],
                })
            else:
                vals.update({
                    'direction_up': plan['direction'],
                    'speed_up': plan['speed'],
                    'smartolt_id_up': plan['id'],
                })
            if plan_id:
                plan_id.write(vals)
            else:
                self.env['cc.isp.plan'].create(vals)
        self._create_product()

    def _create_product(self):
        """Busca o crea el producto recurrente"""
        product_model = self.env['product.product']
        for plan in self.env['cc.isp.plan'].search([]):
            product = product_model.search([('name', '=', plan.name)], limit=1)
            if not product:
                product_model.create({
                    'name': f'{plan.name}',
                    'type': 'service',
                    'recurring_invoice': True,
                    'lst_price': 1.0,  # precio de venta
                    'standard_price': 1.0,  # costo
                    'cabys_code': '86200',
                })