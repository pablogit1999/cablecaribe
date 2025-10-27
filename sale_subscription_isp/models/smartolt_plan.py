# Copyright 2025 Manexware S.A.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import fields, models, api
from odoo.addons.smartolt_connector.models.connection import ConnectionSmartoltApi


class CableCaribePlan(models.Model):
    _name = "smartolt.plan"
    _inherit = ['mail.thread']
    _description = "Cable Caribe Speed Profiles"

    active = fields.Boolean(string='Activo', default=True)
    name = fields.Char(string='Nombre')
    speed_profile_up = fields.Many2one(string='Speed Profile up', comodel_name='smartolt.speed_profile')
    speed_profile_down = fields.Many2one(string='Speed Profile down',comodel_name='smartolt.speed_profile')
    speed_up = fields.Integer(string='Velocidad Up', related='speed_profile_up.speed')
    speed_down = fields.Integer(string='Velocidad Down', related='speed_profile_down.speed')
    only_tv = fields.Boolean(
        string='Solo TV')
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


    def action_get_profiles(self):
        speed_profile = self.env['smartolt.speed_profile']
        speed_profile.action_fetch_speed_profile()
        speed_profile_ids = self.env['smartolt.speed_profile'].search([])
        for profile in speed_profile_ids:
            vals = {
                'name': f"Plan {profile.name.upper()}",
            }
            if profile.direction == 'download':
                vals.update({
                    'speed_profile_down': profile.id
                })
            else:
                vals.update({
                    'speed_profile_up': profile.id
                })
            domain = [('name', '=', f"Plan {profile['name'].upper()}")]
            plan_id = self.with_context(active_test=False).search(domain, limit=1)
            if plan_id:
                was_active = plan_id.active
                plan_id.write(vals)
                if not was_active:
                    plan_id.active = False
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
        prices = self._calculate_price(self.quintil_flag, self.quintil_id)
        if prices:
            iva = prices['simple']['subtotal'] * prices['tax_rate'] / 100
            price_unit = prices['simple']['subtotal'] + iva + prices['simple']['amount_911'] + prices['simple']['amount_red_cross']
            if prices['simple']['subtotal'] > 0.0:
                self.base_amount = prices['simple']['base_amount']
                self.internet = prices['simple']['internet_amount']
                self.tv = prices['simple']['tv_amount']
                self.plan = prices['simple']['plan_amount']
                self.sop = prices['simple']['sop_amount']
                self.subtotal = prices['simple']['subtotal']
                self.iva = iva
                self.tax_911 = prices['simple']['amount_911']
                self.tax_red_cross = prices['simple']['amount_red_cross']
                self.total = round(price_unit, 0)

            iva_duo = prices['duo']['subtotal_duo'] * prices['tax_rate'] / 100
            price_unit_duo = prices['duo']['subtotal_duo'] + iva_duo + prices['duo']['amount_911_duo'] + prices['duo'][
                'amount_red_cross_duo']
            if prices['duo']['subtotal_duo'] > 0.0:
                self.base_amount_duo = prices['duo']['base_amount_duo']
                self.internet_duo = prices['duo']['internet_amount_duo']
                self.tv_duo = prices['duo']['tv_amount_duo']
                self.plan_duo = prices['duo']['plan_amount_duo']
                self.sop_duo = prices['duo']['sop_amount_duo']
                self.subtotal_duo = prices['duo']['subtotal_duo']
                self.iva_duo = iva_duo
                self.tax_911_duo = prices['duo']['amount_911_duo']
                self.tax_red_cross_duo = prices['duo']['amount_red_cross_duo']
                self.total_duo = round(price_unit_duo, 0)

    def _calculate_price(self, quintil_flag, quintil_id):
        """Calcula el precio del plan considerando quintil, impuestos y cargos adicionales"""
        quintil = float(quintil_id.amount or 0.0) if (quintil_id and quintil_flag) else 0.0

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

        result = {
            'tax_rate': tax_rate,
            'simple': {
                'base_amount': base_amount,
                'internet_amount': internet_amount,
                'tv_amount': tv_amount,
                'plan_amount': plan_amount,
                'sop_amount': sop_amount,
                'subtotal': subtotal,
                'amount_911': amount_911,
                'amount_red_cross': amount_red_cross,
            },
            'duo':{
                'base_amount_duo': base_amount_duo,
                'internet_amount_duo': internet_amount_duo,
                'tv_amount_duo': tv_amount_duo,
                'plan_amount_duo': plan_amount_duo,
                'sop_amount_duo': sop_amount_duo,
                'subtotal_duo': subtotal_duo,
                'amount_911_duo': amount_911_duo,
                'amount_red_cross_duo': amount_red_cross_duo,
            }
        }
        return result

    @api.onchange('quintil_flag')
    def _onchange_flag(self):
        if not self.quintil_flag:
            self.quintil_id = None
