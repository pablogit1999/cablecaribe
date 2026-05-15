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
    sop_with_taxes = fields.Float(
        string='SOP con impuestos',
    )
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
    sop_with_taxes_duo = fields.Float(
        string='SOP con impuestos',
    )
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
    has_exoneration = fields.Boolean('¿Tiene Exoneración?')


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

    @api.onchange('quintil_flag')
    def _onchange_flag(self):
        if not self.quintil_flag:
            self.quintil_id = None

    @api.model
    def _get_plan_price_dict(self, *, name, amount, amount_duo, internet_percent,
                             sop_percent, internet_percent_duo, sop_percent_duo, tv_percent, tv_percent_duo,
                             quintil_flag=False, quintil_id=False, exonerado=False, effective_tax_rate=None,
                             internet_tax_rate=None, tv_tax_rate=None, sop_tax_rate=None,
                             effective_internet_tax_rate=None, effective_tv_tax_rate=None,
                             effective_sop_tax_rate=None):
        """Devuelve un diccionario con todos los valores calculados del plan,
        sin escribir nada en la BD.
        """

        # Quintil
        quintil = float(quintil_id.amount or 0.0) if (quintil_id and quintil_flag) else 0.0

        # Producto base (para IVA)
        product = self.env['product.product'].search([('name', '=', name)], limit=1)

        # Productos adicionales (911 y Cruz Roja)
        tax_911 = self.env['product.product'].search([('default_code', '=', '99')], limit=1)
        tax_red_cross = self.env['product.product'].search([('default_code', '=', '02')], limit=1)

        # IVA principal
        tax_rate = product.taxes_id[:1].amount if product.taxes_id else 0.0
        applied_tax_rate = tax_rate
        if exonerado:
            applied_tax_rate = effective_tax_rate if effective_tax_rate is not None else 0.0

        internet_base_tax_rate = internet_tax_rate if internet_tax_rate is not None else tax_rate
        tv_base_tax_rate = tv_tax_rate if tv_tax_rate is not None else tax_rate
        sop_base_tax_rate = sop_tax_rate if sop_tax_rate is not None else tax_rate

        internet_effective_tax_rate = (
            effective_internet_tax_rate if effective_internet_tax_rate is not None else applied_tax_rate
        )
        tv_effective_tax_rate = effective_tv_tax_rate if effective_tv_tax_rate is not None else applied_tax_rate
        sop_effective_tax_rate = effective_sop_tax_rate if effective_sop_tax_rate is not None else applied_tax_rate

        internet_tax_factor = 1 + (internet_base_tax_rate / 100.0)
        tv_tax_factor = 1 + (tv_base_tax_rate / 100.0)
        sop_tax_factor = 1 + (sop_base_tax_rate / 100.0)

        # === PLAN SIMPLE ===
        sop_amount = amount * (sop_percent / 100.0)
        base_amount = amount - quintil - sop_amount
        internet_amount = base_amount * (internet_percent / 100.0) / internet_tax_factor
        tv_amount = base_amount * (tv_percent / 100.0) / tv_tax_factor
        sop_amount_base = sop_amount / sop_tax_factor
        plan_amount = tv_amount + internet_amount
        subtotal = plan_amount + sop_amount_base

        amount_911 = internet_amount * (tax_911.list_price if tax_911 else 0.0) / 100.0
        amount_red_cross = internet_amount * (tax_red_cross.list_price if tax_red_cross else 0.0) / 100.0

        iva = (
            internet_amount * internet_effective_tax_rate / 100.0
            + tv_amount * tv_effective_tax_rate / 100.0
            + sop_amount_base * sop_effective_tax_rate / 100.0
        )
        price_unit = subtotal + iva + amount_911 + amount_red_cross
        total = round(price_unit, 0)

        # === PLAN DÚO ===
        sop_amount_duo = amount_duo * (sop_percent_duo / 100.0)
        base_amount_duo = amount_duo - quintil - sop_amount_duo
        internet_amount_duo = base_amount_duo * (internet_percent_duo / 100.0) / internet_tax_factor
        tv_amount_duo = base_amount_duo * (tv_percent_duo / 100.0) / tv_tax_factor
        sop_amount_duo_base = sop_amount_duo / sop_tax_factor
        plan_amount_duo = tv_amount_duo + internet_amount_duo
        subtotal_duo = plan_amount_duo + sop_amount_duo_base

        amount_911_duo = internet_amount_duo * (tax_911.list_price if tax_911 else 0.0) / 100.0
        amount_red_cross_duo = internet_amount_duo * (tax_red_cross.list_price if tax_red_cross else 0.0) / 100.0

        iva_duo = (
            internet_amount_duo * internet_effective_tax_rate / 100.0
            + tv_amount_duo * tv_effective_tax_rate / 100.0
            + sop_amount_duo_base * sop_effective_tax_rate / 100.0
        )
        price_unit_duo = subtotal_duo + iva_duo + amount_911_duo + amount_red_cross_duo
        total_duo = round(price_unit_duo, 0)

        return {
            'tax_rate': tax_rate,
            'applied_tax_rate': applied_tax_rate,
            'internet_tax_rate': internet_base_tax_rate,
            'tv_tax_rate': tv_base_tax_rate,
            'sop_tax_rate': sop_base_tax_rate,
            'effective_internet_tax_rate': internet_effective_tax_rate,
            'effective_tv_tax_rate': tv_effective_tax_rate,
            'effective_sop_tax_rate': sop_effective_tax_rate,
            'simple': {
                'base_amount': base_amount,
                'internet_amount': internet_amount,
                'tv_amount': tv_amount,
                'plan_amount': plan_amount,
                'sop_amount': sop_amount_base,
                'sop_with_taxes': sop_amount,
                'subtotal': subtotal,
                'amount_911': amount_911,
                'amount_red_cross': amount_red_cross,
                'iva': iva,
                'total': total,
            },
            'duo': {
                'base_amount_duo': base_amount_duo,
                'internet_amount_duo': internet_amount_duo,
                'tv_amount_duo': tv_amount_duo,
                'plan_amount_duo': plan_amount_duo,
                'sop_amount_duo': sop_amount_duo_base,
                'sop_with_taxes_duo': sop_amount_duo,
                'subtotal_duo': subtotal_duo,
                'amount_911_duo': amount_911_duo,
                'amount_red_cross_duo': amount_red_cross_duo,
                'iva_duo': iva_duo,
                'total_duo': total_duo,
            },
        }

    def _apply_plan_price_dict(self, price_dict):
        """Recibe el diccionario de precios y actualiza los campos del registro."""
        for record in self:
            prices = price_dict

            # SIMPLE
            simple = prices.get('simple', {}) or {}
            if simple.get('subtotal', 0.0) > 0.0:
                record.base_amount = simple['base_amount']
                record.internet = simple['internet_amount']
                record.tv = simple['tv_amount']
                record.plan = simple['plan_amount']
                record.sop = simple['sop_amount']
                record.sop_with_taxes = simple['sop_with_taxes']
                record.subtotal = simple['subtotal']
                record.iva = simple['iva']
                record.tax_911 = simple['amount_911']
                record.tax_red_cross = simple['amount_red_cross']
                record.total = simple['total']

            # DÚO
            duo = prices.get('duo', {}) or {}
            if duo.get('subtotal_duo', 0.0) > 0.0:
                record.base_amount_duo = duo['base_amount_duo']
                record.internet_duo = duo['internet_amount_duo']
                record.tv_duo = duo['tv_amount_duo']
                record.plan_duo = duo['plan_amount_duo']
                record.sop_duo = duo['sop_amount_duo']
                record.sop_with_taxes_duo = duo['sop_with_taxes_duo']
                record.subtotal_duo = duo['subtotal_duo']
                record.iva_duo = duo['iva_duo']
                record.tax_911_duo = duo['amount_911_duo']
                record.tax_red_cross_duo = duo['amount_red_cross_duo']
                record.total_duo = duo['total_duo']

    @api.model
    def _get_plan_breakdown_from_dict(self, price_dict, plan_type):
        """Recibe price_dict y el tipo de plan, y devuelve un dict
        con los montos normalizados para TV, Internet, SOP e impuestos.
        """
        # Determinar si usamos simple o dúo
        if plan_type in ('tv', 'simple'):
            src = price_dict.get('simple', {}) or {}
            return {
                'amount_tv': src.get('tv_amount', 0.0),
                'amount_internet': src.get('internet_amount', 0.0),
                'amount_sop': src.get('sop_amount', 0.0),
                'amount_sop_with_taxes': src.get('sop_with_taxes', 0.0),
                'tax_iva': src.get('iva', 0.0),
                'tax_911': src.get('amount_911', 0.0),
                'tax_red_cross': src.get('amount_red_cross', 0.0),
            }
        else:
            src = price_dict.get('duo', {}) or {}
            return {
                'amount_tv': src.get('tv_amount_duo', 0.0),
                'amount_internet': src.get('internet_amount_duo', 0.0),
                'amount_sop': src.get('sop_amount_duo', 0.0),
                'amount_sop_with_taxes': src.get('sop_with_taxes_duo', 0.0),
                'tax_iva': src.get('iva_duo', 0.0),
                'tax_911': src.get('amount_911_duo', 0.0),
                'tax_red_cross': src.get('amount_red_cross_duo', 0.0),
            }

    def action_calculate_price(self):
        for record in self:
            price_dict = self._get_plan_price_dict(
                name=record.name,
                amount=record.amount,
                amount_duo=record.amount_duo,
                internet_percent=record.internet_percent,
                sop_percent=record.sop_percent,
                internet_percent_duo=record.internet_percent_duo,
                sop_percent_duo=record.sop_percent_duo,
                tv_percent=record.tv_percent,
                tv_percent_duo=record.tv_percent_duo,
                quintil_flag=record.quintil_flag,
                quintil_id=record.quintil_id,
                exonerado=record.has_exoneration
            )
            record._apply_plan_price_dict(price_dict)



