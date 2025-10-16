# Copyright 2025 Manexware S.A.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import fields, models, api
from odoo.addons.smartolt_connector.models.connection import ConnectionSmartoltApi


class CableCaribePlan(models.Model):
    _name = "smartolt.plan"
    _inherit = ['mail.thread']
    _description = "Cable Caribe Plan"

    active = fields.Boolean(string='Activo', default=True)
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
        digits=(16, 6),
        required=False)
    sop_percent = fields.Float(
        string='% SOP',
        digits=(16, 6),
        required=False)
    internet_percent = fields.Float(
        string='% Internet',
        digits=(16, 6),
        required=False)
    tv_percent_duo = fields.Float(
        string='% TV DUO',
        digits=(16, 6),
        required=False)
    sop_percent_duo = fields.Float(
        string='% SOP DUO',
        digits=(16, 6),
        required=False)
    internet_percent_duo = fields.Float(
        string='% Internet DUO',
        digits=(16, 6),
        required=False)
    base_amount = fields.Float(
        string='Monto',
        digits=(16, 6),
        required=False)
    internet = fields.Float(
        string='Internet',
        digits=(16, 6),
        required=False)
    tv = fields.Float(
        string='TV',
        digits=(16, 6),
        required=False)
    plan = fields.Float(
        string='Plan',
        digits=(16, 6),
        required=False)
    sop = fields.Float(
        string='SOP',
        digits=(16, 6),
        required=False)
    subtotal = fields.Float(
        string='SubTotal',
        digits=(16, 6),
        required=False)
    iva = fields.Float(
        string='IVA',
        digits=(16, 6),
        required=False)
    tax_911 = fields.Float(
        string='911',
        digits=(16, 6),
        required=False)
    tax_red_cross = fields.Float(
        string='Cruz Roja',
        digits=(16, 6),
        required=False)
    total = fields.Float(
        string='Total',
        digits=(16, 2),
        required=False)
    base_amount_duo = fields.Float(
        string='Monto DUO',
        digits=(16, 6),
        required=False)
    internet_duo = fields.Float(
        string='Internet',
        digits=(16, 6),
        required=False)
    tv_duo = fields.Float(
        string='TV',
        digits=(16, 6),
        required=False)
    plan_duo = fields.Float(
        string='Plan',
        digits=(16, 6),
        required=False)
    sop_duo = fields.Float(
        string='SOP',
        digits=(16, 6),
        required=False)
    subtotal_duo = fields.Float(
        string='SubTotal',
        digits=(16, 6),
        required=False)
    iva_duo = fields.Float(
        string='IVA',
        digits=(16, 6),
        required=False)
    tax_911_duo = fields.Float(
        string='911',
        digits=(16, 6),
        required=False)
    tax_red_cross_duo = fields.Float(
        string='Cruz Roja',
        digits=(16, 6),
        required=False)
    total_duo = fields.Float(
        string='Total',
        digits=(16, 2),
        required=False)
    quintil_flag = fields.Boolean(
        string='Tiene quintil?',
        required=False)
    quintil_id = fields.Many2one(
        comodel_name='cable.caribe.quintil',
        string='Quintil',
        required=False)
    download_speed_profile_name = fields.Char(
        string='Download_speed_profile_name',
        required=False)
    upload_speed_profile_name = fields.Char(
        string='Upload_speed_profile_name',
        required=False)

    def action_get_profiles(self):
        conn = ConnectionSmartoltApi(self.env.company.smartolt_url, self.env.company.smartolt_api_key)
        json_data = conn.get_speed_profiles()
        data = json_data['data']['response']
        for plan in data:
            if plan['type'] == 'iptv':
                plan['type'] = 'tv'
            plan_id = self.env['smartolt.plan'].search([('name', '=', f"Plan {plan['name']}")], limit=1)

            vals = {
                'name': f"Plan {plan['name']}",
                'download_speed_profile_name': plan['name'],
                'upload_speed_profile_name': plan['name'],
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
                self.env['smartolt.plan'].create(vals)
        self._create_product()

    def _create_product(self):
        """Busca o crea el producto recurrente"""
        product_model = self.env['product.product']
        for plan in self.env['smartolt.plan'].search([]):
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

    def action_calculate_price(self):
        """Calcula el precio del plan considerando quintil, impuestos y cargos adicionales"""
        quintil = self.quintil_id.amount if self.quintil_flag else 0.0

        # Buscar producto base
        product = self.env['product.product'].search([('name', '=', self.name)], limit=1)

        # Buscar productos adicionales (911 y Cruz Roja) → idealmente deberían ser account.tax
        tax_911 = self.env['product.product'].search([('default_code', '=', '99')], limit=1)
        tax_red_cross = self.env['product.product'].search([('default_code', '=', '02')], limit=1)

        # IVA principal
        tax_rate = product.taxes_id[:1].amount if product.taxes_id else 0.0

        # Determinar base_amount (plan simple o dúo)
        amount = self.amount
        amount_duo = self.amount_duo
        # Calcular componentes del plan
        internet_percent = self.internet_percent
        sop_percent = self.sop_percent
        internet_percent_duo = self.internet_percent_duo
        sop_percent_duo = self.sop_percent_duo

        tax = 1 + (tax_rate / 100)
        sop_amount = amount * (sop_percent / 100.0)
        base_amount = amount - quintil - sop_amount
        internet_amount = base_amount * (internet_percent / 100.0) / tax
        tv_amount = base_amount * (self.tv_percent / 100.0) / tax
        plan_amount = tv_amount + internet_amount
        subtotal = plan_amount + (sop_amount / tax)
        amount_911 = internet_amount * (tax_911.list_price if tax_911 else 0.0) / 100
        amount_red_cross = internet_amount * (tax_red_cross.list_price if tax_red_cross else 0.0) / 100

        sop_amount_duo = amount_duo * (sop_percent_duo / 100.0)
        base_amount_duo = amount_duo - quintil - sop_amount_duo
        internet_amount_duo = base_amount_duo * (internet_percent_duo / 100.0) / tax
        tv_amount_duo = base_amount_duo * (self.tv_percent_duo / 100.0) / tax
        plan_amount_duo = tv_amount_duo + internet_amount_duo
        subtotal_duo = plan_amount_duo + (sop_amount_duo / tax)
        amount_911_duo = internet_amount_duo * (tax_911.list_price if tax_911 else 0.0) / 100
        amount_red_cross_duo = internet_amount_duo * (tax_red_cross.list_price if tax_red_cross else 0.0) / 100

        # Aplicar impuestos según plan
        if self.plan_type == 'tv':
            price_unit = subtotal
            self.tax_911 = 0.00
            self.tax_red_cross = 0.00
            self.total = round(price_unit, 0)
        else:
            iva = subtotal * tax_rate / 100
            price_unit = subtotal + iva + amount_911 + amount_red_cross
            if subtotal > 0.0:
                self.base_amount = base_amount
                self.internet = internet_amount
                self.tv = tv_amount
                self.plan= plan_amount
                self.sop = sop_amount
                self.subtotal = subtotal
                self.iva = iva
                self.tax_911 = amount_911
                self.tax_red_cross = amount_red_cross
                self.total = round(price_unit, 0)

            iva_duo = subtotal_duo * tax_rate / 100
            price_unit_duo = subtotal_duo + iva_duo + amount_911_duo + amount_red_cross_duo
            if subtotal_duo > 0.0:
                self.base_amount_duo = base_amount_duo
                self.internet_duo = internet_amount_duo
                self.tv_duo = tv_amount_duo
                self.plan_duo= plan_amount_duo
                self.sop_duo = sop_amount_duo
                self.subtotal_duo = subtotal_duo
                self.iva_duo = iva_duo
                self.tax_911_duo = amount_911_duo
                self.tax_red_cross_duo = amount_red_cross_duo
                self.total_duo = round(price_unit_duo, 0)

    @api.onchange('quintil_flag')
    def _onchange_flag(self):
        if not self.quintil_flag:
            self.quintil_id= None
