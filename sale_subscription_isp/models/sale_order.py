# Copyright 2025 Manexware S.A.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
import logging

from dateutil.relativedelta import relativedelta

from odoo import fields, models, api, _
from odoo.exceptions import UserError, ValidationError
from odoo.tools import float_round
from odoo.addons.smartolt_connector.models.connection import ConnectionSmartoltApi


_logger = logging.getLogger(__name__)


class SaleOrder(models.Model):
    _inherit = 'sale.order'
    _order = 'name desc'
    _rec_name = 'contract_number'

    quintil_flag = fields.Boolean(
        string='Tiene quintil?',
        required=False)
    quintil_id = fields.Many2one(
        comodel_name='cable.caribe.quintil',
        string='Quintil',
        store=True)
    subsidy_months = fields.Integer(string="Meses de subsidio")
    subsidy_months_old = fields.Integer(string="Meses de subsidio anterior")
    alert_flag = fields.Boolean(
        string='seleccionar quintil?',
        required=False)

    @api.onchange('quintil_flag')
    def _onchange_activated(self):
        if self.quintil_flag:
            self.subsidy_months = self.partner_id.subsidy_months
            self.alert_flag = True
        else:
            self.alert_flag = False
            self.subsidy_months = 0

    activated = fields.Boolean(string="Servicio Activado", default=False)
    cutting_days = fields.Integer(string='Días para corte', default=24)
    price_internet = fields.Monetary(string='Precio Internet', currency_field='company_currency_id')
    price_tv = fields.Monetary(string='Precio TV', currency_field='company_currency_id')
    company_currency_id = fields.Many2one(
        comodel_name='res.currency', string="Moneda", required=True,
        default=lambda self: self.env.company.currency_id)
    contract_number = fields.Char(string="No. Contrato")
    subscription_state = fields.Selection(
        selection_add=[
            ('8_cut', 'Cortado'),
            ('9_to_install', 'Por Instalar'),
            ('10_to_reinstall', 'Por Reinstalar'),
            ('11_removed', 'Retirado'),
            ('12_rejected', 'Rechazado'),
        ],
        ondelete={
            '8_cut': 'cascade',
            '9_to_install': 'cascade',
            '10_to_reinstall': 'cascade',
            '11_removed': 'cascade',
            '12_rejected': 'cascade',
        }
    )
    plan_type = fields.Selection(
        string='Tipo plan',
        selection=[('simple', 'Internet'),
                   ('duo', 'Internet + CATV'),
                   ('tv', 'CATV'), ],
        tracking=True,
        default='simple',
        required=True, )
    sale_plan_id = fields.Many2one(
        comodel_name='smartolt.plan',
        string="Producto",
        tracking=True,
        required=False)
    customer_type = fields.Selection([
        ('corporate', 'Corporativo'),
        ('residential', 'Residencial'),
        ('standard', 'Normal'),
        ('other', 'Otro'),
    ], string="Tipo cliente", required=True)
    route_type = fields.Char(string="Tipo ruta")
    installment_ids = fields.One2many(
        comodel_name='subscription.installment',
        inverse_name='subscription_id',
        string='Historial de Pago / cuotas',
        required=False)
    description = fields.Text(string="Descripción")
    contract_date = fields.Date(string="Fecha de Contrato", tracking=True)

    olt = fields.Char(string="OLT")
    router = fields.Char(string="Router")
    nap = fields.Char(string="Nap")
    serial_no = fields.Char(string="Serial No")
    ips = fields.Char(string="IPS")
    ipv6s = fields.Char(string="IPv6s")
    macs = fields.Char(string="MACs")
    vlan = fields.Char(string="VLANs")
    pppoe = fields.Char(string="PPPoE")
    box = fields.Char(string="Caja")
    vineta = fields.Char(string="Vineta")
    precinto = fields.Char(string="Precinto")
    technology = fields.Char(string="Tecnología")
    type_contract = fields.Selection(
        string='Tipo de contrato',
        selection=[('post', 'Postpago'),
                   ('pre', 'Prepago'), ]
    )
    duration = fields.Integer(string="Duración", compute="_compute_meses_diferencia", store=True)
    penalidad = fields.Float(string="Penalidad")

    # CAMPOS DE PROMOCIÓN
    promotion_id = fields.Many2one('subscription.promotion', string='Promoción Aplicada', tracking=True)

    quote_due = fields.Integer(string='Cuotas vencidas')
    balance_payment = fields.Float(string='Saldo a pagar')
    quote_due_flag = fields.Boolean(string='Tiene cuotas vencidas?', compute='_compute_quote_due_flag', store=True)
    days_cut = fields.Integer(string='Días para corte', default=24)

    street = fields.Char(string='Calle', related='location_id.street', readonly=False)
    street2 = fields.Char(string='Calle 2', related='location_id.street2', readonly=False)
    zip = fields.Char(string='Código postal', change_default=True, related='location_id.zip', readonly=False)
    city = fields.Char(string='Ciudad', related='location_id.city', readonly=False)
    state_id = fields.Many2one("res.country.state", string='Provincia', ondelete='restrict',
                               domain="[('country_id', '=?', country_id)]", related='location_id.state_id', readonly=False)
    country_id = fields.Many2one('res.country', string='País', ondelete='restrict', related='location_id.country_id', readonly=False)
    country_code = fields.Char(related='country_id.code', string="Código País")
    county_id = fields.Many2one("res.country.county", string="Canton", related='location_id.county_id', readonly=False)
    district_id = fields.Many2one("res.country.district", string="District", related='location_id.district_id', readonly=False)
    neighborhood_id = fields.Many2one("res.country.neighborhood", string="Neighborhood", related='location_id.neighborhood_id', readonly=False)
    partner_latitude = fields.Float(string='Latitud', digits=(10, 7), tracking=True, related='location_id.partner_latitude', readonly=False)
    partner_longitude = fields.Float(string='Longitud', digits=(10, 7), tracking=True, related='location_id.partner_longitude', readonly=False)
    was_imported = fields.Boolean(
        string='Fue importado',
        required=False)
    advance_balance = fields.Monetary("Abonos", compute='compute_advance_balance')
    # location_id = fields.Many2one('res.partner', string='Ubicación')
    amount_total_plan = fields.Monetary('Total Plan')
    amount_total_due = fields.Monetary('Total a pagar', compute='compute_amount_total_due')
    location_id = fields.Many2one('res.partner', compute='compute_location', string='Ubicación', store=True)


    @api.depends('partner_id', 'contract_number')
    def compute_location(self):
        for record in self:
            locations = record.partner_id.child_ids.filtered(lambda x:x.name == record.contract_number)
            if locations:
                record.location_id = locations[0]
            else:
                vals = {'name': record.contract_number,
                        'parent_id': record.partner_id.id,
                        'type': 'other',
                        'street': record.partner_id.street,
                        'street2': record.partner_id.street2,
                        'zip': record.partner_id.zip,
                        'country_id': record.partner_id.country_id.id,
                        'county_id': record.partner_id.county_id.id,
                        'district_id': record.partner_id.district_id.id,
                        'neighborhood_id': record.partner_id.neighborhood_id.id,
                        'partner_latitude': record.partner_id.partner_latitude,
                        'partner_longitude': record.partner_id.partner_longitude,}
                location = self.env['res.partner'].create(vals)
                record.location_id = location.id

    @api.depends('quote_due')
    def _compute_quote_due_flag(self):
        for record in self:
            record.quote_due_flag = record.quote_due > 0

    @api.model
    def _get_display_name(self):
        return self.contract_number

    def name_get(self):
        result = []
        for record in self:
            if record.is_subscription and hasattr(record, 'contract_number') and record.contract_number:
                name = f"Contrato: {record.contract_number} - {record.partner_id.name}"
            else:
                name = record.name
            result.append((record.id, name))
        return result

    @api.model
    def name_search(self, name='', args=None, operator='ilike', limit=100):
        if args is None:
            args = []

        domain = args.copy()

        if name:
            domain = ['|', '|', '|',
                      ('name', operator, name),
                      ('contract_number', operator, name),
                      ('partner_id.name', operator, name),
                      ('partner_id.vat', operator, name)
                      ] + domain

        records = self.search(domain, limit=limit)
        return records.name_get()

    def get_formview_id(self, access_uid=None):
        """Forzar siempre una vista específica al abrir el formulario."""
        view = self.env.ref('sale_subscription_isp.sale_subscription_isp_form', raise_if_not_found=False)
        if view:
            return view.id
        return super().get_formview_id(access_uid=access_uid)

    def action_create_order_line(self):
        self.order_line.unlink()
        tipo = self.env.context.get('tipo')
        if tipo == 'QUINTIL 1':
            self.quintil_id = self.env['cable.caribe.quintil'].search([('name', '=', 'QUINTIL 1')], limit=1)
        elif tipo == 'QUINTIL 2':
            self.quintil_id = self.env['cable.caribe.quintil'].search([('name', '=', 'QUINTIL 2')], limit=1)
        elif tipo == 'QUINTIL 3':
            self.quintil_id = self.env['cable.caribe.quintil'].search([('name', '=', 'QUINTIL 3')], limit=1)
        elif tipo == 'DELETE':
            self.quintil_id = None
        self.order_line = self._create_order_line(self.sale_plan_id, self.plan_type, self.quintil_flag, self.quintil_id)
        self.alert_flag = False
        # self.action_confirm()

    def _create_order_line(self, smartolt_plan_id, plan_type='simple', quintil_flag=False, quintil_id=None):
        plan_type_selected = plan_type
        product_id = self.env['product.product'].search([('name', '=', smartolt_plan_id.name)], limit=1)
        if not product_id:
            return None
        order_lines = []
        tax_rate = product_id.taxes_id[:1].amount if product_id.taxes_id else 0
        tax = 1 + (tax_rate / 100)
        prices = smartolt_plan_id._calculate_price(quintil_flag, quintil_id)
        if smartolt_plan_id.only_tv:
            plan_type_selected = 'tv'
        if plan_type_selected == 'tv':
            final_price_unit = prices['simple']['plan_amount']
        elif plan_type_selected == 'simple':
            final_price_unit = prices['simple']['plan_amount']
        else:
            final_price_unit = prices['duo']['plan_amount_duo']
        order_lines.append((0, 0, {
            'product_id': product_id.id,
            'product_uom_qty': 1,
            'price_unit': final_price_unit,
            'name': f"{product_id.name} - {plan_type_selected}",
        }))

        product_support = self.env['product.product'].search([('default_code', '=', 'SOPORTE')], limit=1)
        if product_support:
            if plan_type_selected == 'tv':
                sop_price_unit = prices['simple']['sop_amount'] / tax
            elif plan_type_selected == 'simple':
                sop_price_unit = prices['simple']['sop_amount'] / tax
            else:
                sop_price_unit = prices['duo']['sop_amount_duo'] / tax
            order_lines.append((0, 0, {
                'product_id': product_support.id,
                'name': product_support.name,
                'product_uom_qty': 1,
                'price_unit': sop_price_unit,
            }))

        if plan_type_selected != 'tv':
            for code in ['02', '99']:
                if code == '99':
                    if plan_type_selected == 'simple':
                        amount = prices['simple']['amount_911']
                    else:
                        amount = prices['duo']['amount_911_duo']
                else:
                    if plan_type_selected == 'simple':
                        amount = prices['simple']['amount_red_cross']
                    else:
                        amount = prices['duo']['amount_red_cross_duo']
                tax_product = self.env['product.product'].search([('default_code', '=', code)], limit=1)
                if tax_product:
                    order_lines.append((0, 0, {
                        'product_id': tax_product.id,
                        'name': tax_product.name,
                        'product_uom_qty': 1,
                        'price_unit': amount,
                    }))
        return order_lines

    def action_confirm(self):
        res = super().action_confirm()
        if self.installment_ids:
            self.installment_ids.unlink()
        self.create_quotas()
        return res


    @api.onchange('sale_plan_id' , 'plan_type')
    def calculate_price(self):
        for sub in self:
            plan = sub.sale_plan_id
            quintil_amount = sub.quintil_id.amount if sub.quintil_id else 0.0
            tax_911_product = self.env['product.product'].search([('default_code', '=', '99')], limit=1)
            tax_red_cross_product = self.env['product.product'].search([('default_code', '=', '02')], limit=1)
            # Obtener tasa de IVA
            main_product = self.env['product.product'].search([('name', '=', plan.name)], limit=1)
            tax_rate = main_product.taxes_id[:1].amount if main_product.taxes_id else 13.0
            tax_multiplier = 1 + (tax_rate / 100)
            # Tipo de plan
            is_duo = sub.plan_type == 'duo'
            is_tv_only = sub.plan_type == 'tv'
            if is_duo:
                base_amount = plan.amount_duo
                sop_percent = plan.sop_percent_duo
                internet_percent = plan.internet_percent_duo
                tv_percent = plan.tv_percent_duo
            else:
                base_amount = plan.amount
                sop_percent = plan.sop_percent
                internet_percent = plan.internet_percent
                tv_percent = plan.tv_percent
            sop_ulti = base_amount * (sop_percent / 100.0)
            sop_amount = sop_ulti / tax_multiplier
            net_amount = base_amount - quintil_amount - sop_ulti

            # TV e Internet cálculo
            internet_amount = net_amount * (internet_percent / 100.0) / tax_multiplier
            tv_amount = net_amount * (tv_percent / 100.0) / tax_multiplier
            # Plan base sin impuestos
            plan_base_amount = internet_amount + tv_amount
            # Calcular impuestos adicionales
            tax_911_amount = 0.0
            tax_red_cross_amount = 0.0
            if not is_tv_only:
                tax_911_rate = tax_911_product.list_price if tax_911_product else 0.0
                tax_red_cross_rate = tax_red_cross_product.list_price if tax_red_cross_product else 0.0
                tax_911_amount = internet_amount * (tax_911_rate / 100.0)
                tax_red_cross_amount = internet_amount * (tax_red_cross_rate / 100.0)
            # Soporte
            sop_final = sop_amount
            pre_calculated = plan_base_amount + sop_final
            # Calcular IVA sobre el plan base
            iva_amount = pre_calculated * (tax_rate / 100.0)
            # Obtener producto de instalación (PASUB)
            pasub_product = self.env['product.product'].search([('default_code', '=', 'PASUB')], limit=1)
            tax_rate_pasub = pasub_product.taxes_id[:1].amount if pasub_product.taxes_id else 13.0
            pasub_price = pasub_product.list_price if pasub_product else 0.0
            sub.price_internet = internet_amount
            sub.price_tv = tv_amount
            sub.amount_total_plan = net_amount


    def action_create_quotas(self):
        if not self.installment_ids:
            self.create_quotas()
        else:
            pass  # TODO: adicionar comportamiento cuando se cambia de plan se debe actualizar las cuotas que tengan vigencia en la fecha de cambio de plan

    def action_change_plan(self):
        for sub in self:
            # Calcular fecha de inicio con regla de >15 días
            start_date = self._calculate_billing_start_date()
            # Crear meses de cuotas según quintil
            months_to_create_with_quintil = 37  # 1 instalación + 36 cuotas de servicio
            months_to_create_not_quintil = 13  # 1 instalación + 12 cuotas de servicio
            plan = sub.sale_plan_id
            if not plan:
                continue
            # Datos base para cálculos
            quintil_amount = sub.quintil_id.amount if sub.quintil_id else 0.0
            tax_911_product = self.env['product.product'].search([('default_code', '=', '99')], limit=1)
            tax_red_cross_product = self.env['product.product'].search([('default_code', '=', '02')], limit=1)
            # Obtener tasa de IVA
            main_product = self.env['product.product'].search([('name', '=', plan.name)], limit=1)
            tax_rate = main_product.taxes_id[:1].amount if main_product.taxes_id else 13.0
            tax_multiplier = 1 + (tax_rate / 100)
            # Tipo de plan
            is_duo = sub.plan_type == 'duo'
            is_tv_only = sub.plan_type == 'tv'
            if is_duo:
                base_amount = plan.amount_duo
                sop_percent = plan.sop_percent_duo
                internet_percent = plan.internet_percent_duo
                tv_percent = plan.tv_percent_duo
            else:
                base_amount = plan.amount
                sop_percent = plan.sop_percent
                internet_percent = plan.internet_percent
                tv_percent = plan.tv_percent
            sop_ulti = base_amount * (sop_percent / 100.0)
            sop_amount = sop_ulti / tax_multiplier
            net_amount = base_amount - quintil_amount - sop_ulti

            # TV e Internet cálculo
            internet_amount = net_amount * (internet_percent / 100.0) / tax_multiplier
            tv_amount = net_amount * (tv_percent / 100.0) / tax_multiplier
            # Plan base sin impuestos
            plan_base_amount = internet_amount + tv_amount
            # Calcular impuestos adicionales
            tax_911_amount = 0.0
            tax_red_cross_amount = 0.0
            if not is_tv_only:
                tax_911_rate = tax_911_product.list_price if tax_911_product else 0.0
                tax_red_cross_rate = tax_red_cross_product.list_price if tax_red_cross_product else 0.0
                tax_911_amount = internet_amount * (tax_911_rate / 100.0)
                tax_red_cross_amount = internet_amount * (tax_red_cross_rate / 100.0)
            # Soporte
            sop_final = sop_amount
            pre_calculated = plan_base_amount + sop_final
            # Calcular IVA sobre el plan base
            iva_amount = pre_calculated * (tax_rate / 100.0)
            # Obtener producto de instalación (PASUB)
            pasub_product = self.env['product.product'].search([('default_code', '=', 'PASUB')], limit=1)
            # Instalación y primera cuota con MISMA fecha
            current_date = start_date
            months_to_create = months_to_create_with_quintil if quintil_amount > 0 else months_to_create_not_quintil
            for line in sub.installment_ids.filtered(lambda x: x.state in 'pending' and x.name.startswith('2')):
                # Cuotas de servicio mensual
                service_base = plan_base_amount + sop_final
                # Aplicar promoción automáticamente
                promotion_result = self._apply_promotion_discount_auto(service_base, line.month_index)
                service_total = promotion_result['final_amount']
                has_promotion = promotion_result['has_promotion']
                service_iva = service_total * (tax_rate / 100.0)
                final_total = service_total + service_iva + tax_911_amount + tax_red_cross_amount
                vals = {
                    'subscription_id': sub.id,
                    'contract_number': sub.contract_number,
                    'partner_id': sub.partner_id.id,
                    'currency_id': sub.company_id.currency_id.id,
                    'amount_internet': internet_amount,
                    'amount_tv': tv_amount,
                    'amount_sop': sop_final,
                    'tax_iva': service_iva,
                    'tax_911': tax_911_amount,
                    'tax_red_cross': tax_red_cross_amount,
                    'amount_total': float_round(int(final_total), 2),
                    'promotion_applied': has_promotion,
                }
                if promotion_result['has_promotion']:
                    vals['amount_internet'] = internet_amount * (1 - (promotion_result['discount_percent'] / 100))
                    vals['amount_tv'] = tv_amount * (1 - (promotion_result['discount_percent'] / 100))
                    vals['amount_sop'] = sop_final * (1 - (promotion_result['discount_percent'] / 100))
                    vals['tax_911'] = tax_911_amount * (1 - (promotion_result['discount_percent'] / 100))
                    vals['tax_red_cross'] = tax_red_cross_amount * (1 - (promotion_result['discount_percent'] / 100))
                    final_total = service_total + service_iva + vals['tax_911'] + vals['tax_red_cross']
                    vals['amount_total'] = float_round(int(final_total), 2)
                if sub.promotion_id and self.promotion_id.promo_type == 'disc' and final_total == 0:
                    vals.update({
                        'state': 'paid',
                        'payment_date': fields.Date.today()
                    })
                line.write(vals)
            sub.message_post(body=_('Cuotas actualizadas correctamente.'))
            if not self.serial_no:
                raise UserError('Contrato sin Serie')
            company = self.company_id
            conn = ConnectionSmartoltApi(company.smartolt_url, company.smartolt_api_key)
            upload_speed_profile_name = self.sale_plan_id.speed_profile_up
            download_speed_profile_name = self.sale_plan_id.speed_profile_down
            # _logger.info("Payload authorize_onu: %s", payload_authorize)
            json_data_authorize = conn.update_onu_speed_profiles(self.serial_no,
                                                                 upload_speed_profile_name,
                                                                 download_speed_profile_name)
            _logger.info("Respuesta authorize_onu: %s", json_data_authorize)
            if json_data_authorize.get('status') and json_data_authorize.get('response_code') == 'success':
                sub.message_post(body=_('Velocidad actualizada en Smar'))
            else:
                sub.message_post(body=_('Velocidad actualizada'))
            # TODO actualizar velocidad smartolt

    def action_add_additional_services(self):
        view = self.env.ref('sale_subscription_isp.view_subscription_additional_service_form')
        return {
            'type': 'ir.actions.act_window',
            'name': 'Mi formulario',
            'res_model': 'subscription.installment',
            'view_mode': 'form',
            'view_id': view.id,
            'target': 'new',  # o 'current'
            'context': { # conservar contexto actual (opcional pero recomendado)
                'default_subscription_id': self.id,
                'default_name': '400000'
            }
        }

    def update_address(self):
        if self.was_imported:
            vals = {
                'street': self.partner_id.street,
                'street2': self.partner_id.street2,
                'city': self.partner_id.city,
                'country_id': self.partner_id.country_id.id,
                'state_id': self.state_id.id,
                'county_id': self.partner_id.county_id.id,
                'district_id': self.partner_id.district_id.id,
                'neighborhood_id': self.partner_id.neighborhood_id.id,
                'zip': self.partner_id.zip,
                'partner_latitude': self.partner_id.partner_latitude,
                'partner_longitude': self.partner_id.partner_longitude,
            }
            self.write(vals)

    def create_quotas(self):
        for sub in self:
            # Calcular fecha de inicio con regla de >15 días
            start_date = self._calculate_billing_start_date()
            # Crear meses de cuotas según quintil
            months_to_create_with_quintil = 37  # 1 instalación + 36 cuotas de servicio
            months_to_create_not_quintil = 13  # 1 instalación + 12 cuotas de servicio
            plan = sub.sale_plan_id
            if not plan:
                continue
            # Datos base para cálculos
            quintil_amount = sub.quintil_id.amount if sub.quintil_id else 0.0
            tax_911_product = self.env['product.product'].search([('default_code', '=', '99')], limit=1)
            tax_red_cross_product = self.env['product.product'].search([('default_code', '=', '02')], limit=1)
            # Obtener tasa de IVA
            main_product = self.env['product.product'].search([('name', '=', plan.name)], limit=1)
            tax_rate = main_product.taxes_id[:1].amount if main_product.taxes_id else 13.0
            tax_multiplier = 1 + (tax_rate / 100)
            # Tipo de plan
            is_duo = sub.plan_type == 'duo'
            is_tv_only = sub.plan_type == 'tv'
            if is_duo:
                base_amount = plan.amount_duo
                sop_percent = plan.sop_percent_duo
                internet_percent = plan.internet_percent_duo
                tv_percent = plan.tv_percent_duo
            else:
                base_amount = plan.amount
                sop_percent = plan.sop_percent
                internet_percent = plan.internet_percent
                tv_percent = plan.tv_percent
            sop_ulti = base_amount * (sop_percent / 100.0)
            sop_amount = sop_ulti / tax_multiplier
            net_amount = base_amount - quintil_amount - sop_ulti

            # TV e Internet cálculo
            internet_amount = net_amount * (internet_percent / 100.0) / tax_multiplier
            tv_amount = net_amount * (tv_percent / 100.0) / tax_multiplier
            # Plan base sin impuestos
            plan_base_amount = internet_amount + tv_amount
            # Calcular impuestos adicionales
            tax_911_amount = 0.0
            tax_red_cross_amount = 0.0
            if not is_tv_only:
                tax_911_rate = tax_911_product.list_price if tax_911_product else 0.0
                tax_red_cross_rate = tax_red_cross_product.list_price if tax_red_cross_product else 0.0
                tax_911_amount = internet_amount * (tax_911_rate / 100.0)
                tax_red_cross_amount = internet_amount * (tax_red_cross_rate / 100.0)
            # Soporte
            sop_final = sop_amount
            pre_calculated = plan_base_amount + sop_final
            # Calcular IVA sobre el plan base
            iva_amount = pre_calculated * (tax_rate / 100.0)
            # Obtener producto de instalación (PASUB)
            pasub_product = self.env['product.product'].search([('default_code', '=', 'PASUB')], limit=1)
            tax_rate_pasub = pasub_product.taxes_id[:1].amount if pasub_product.taxes_id else 13.0
            pasub_price = pasub_product.list_price if pasub_product else 0.0
            pasub_price_tax = pasub_price * (tax_rate_pasub / 100.0)
            pasub_price_total = pasub_price + pasub_price_tax
            # Instalación y primera cuota con MISMA fecha
            current_date = start_date
            months_to_create = months_to_create_with_quintil if quintil_amount > 0 else months_to_create_not_quintil
            for i in range(months_to_create):
                # Instalación y primera cuota de servicio tienen la MISMA fecha base
                if i == 0:  # Cuota de instalación
                    start = current_date
                    end = start + relativedelta(day=31)  # Último día del mes actual
                    due = end + relativedelta(months=1, day=1)  # Primer día del mes siguiente
                else:  # Cuotas de servicio
                    # La primera cuota de servicio usa la MISMA fecha que instalación
                    if i == 1:
                        start = current_date  # MISMA fecha que instalación
                    else:
                        start = current_date + relativedelta(months=i - 1)  # Meses siguientes
                    start = start.replace(day=1)  # Primer día del mes
                    end = start + relativedelta(day=31)  # Último día del mes
                    due = end + relativedelta(months=1, day=1)  # Primer día del mes siguiente
                month_index = i + 1
                if month_index == 1:
                    installment_code = "100000"  # Cuota de instalación
                else:
                    sequential_number = month_index - 1
                    installment_code = f"2{sequential_number:05d}"
                current_subsidy = quintil_amount if (sub.quintil_flag and month_index <= sub.subsidy_months) else 0.0
                # Calcular valores según tipo de cuota
                currency = sub.currency_id or sub.company_id.currency_id
                order_total_rounded = sub.amount_total
                if month_index == 1 and not self.was_imported:
                    # Cuota de instalación (PASUB)
                    if sub.promotion_id and sub.promotion_id.promo_type == 'cort':
                        courtesy_percentage = sub.promotion_id.subs_discount
                        final_total = pasub_price_total * (1 - (courtesy_percentage / 100))
                        pasub_final = pasub_price * (1 - (courtesy_percentage / 100))
                        tax_final = pasub_price_tax * (1 - (courtesy_percentage / 100))
                    else:
                        final_total = pasub_price_total
                        pasub_final = pasub_price
                        tax_final = pasub_price_tax
                    vals = {
                        'name': installment_code,
                        'subscription_id': sub.id,
                        'contract_number': sub.contract_number,
                        'partner_id': sub.partner_id.id,
                        'start': start,
                        'end': end,
                        'due': due,
                        'month_index': month_index,
                        'currency_id': currency.id,
                        'amount_internet': 0.0,
                        'amount_tv': 0.0,
                        'amount_subsidy': 0.0,
                        'amount_sop': pasub_final,
                        'tax_iva': tax_final,
                        'tax_911': 0.0,
                        'tax_red_cross': 0.0,
                        'amount_total': float_round(int(final_total),2),
                        'promotion_applied': False,  # Instalación no tiene promoción
                    }
                    if sub.promotion_id and self.promotion_id.promo_type == 'cort' and self.promotion_id.subs_discount == 100:
                        vals.update({
                            'state': 'paid',
                            'payment_date': fields.Date.today()
                        })
                    self.env['subscription.installment'].create(vals)
                if month_index > 1:
                    # Cuotas de servicio mensual
                    service_base = plan_base_amount + sop_final
                    # Aplicar promoción automáticamente
                    promotion_result = self._apply_promotion_discount_auto(service_base, month_index)
                    service_total = promotion_result['final_amount']
                    has_promotion = promotion_result['has_promotion']
                    service_iva = service_total * (tax_rate / 100.0)
                    final_total = service_total + service_iva + tax_911_amount + tax_red_cross_amount
                    vals = {
                        'name': installment_code,
                        'subscription_id': sub.id,
                        'contract_number': sub.contract_number,
                        'partner_id': sub.partner_id.id,
                        'start': start,
                        'end': end,
                        'due': due,
                        'month_index': month_index,
                        'currency_id': sub.company_id.currency_id.id,
                        'amount_internet': internet_amount,
                        'amount_tv': tv_amount,
                        'amount_subsidy': current_subsidy,
                        'amount_sop': sop_final,
                        'tax_iva': service_iva,
                        'tax_911': tax_911_amount,
                        'tax_red_cross': tax_red_cross_amount,
                        'amount_total': float_round(int(final_total),2),
                        'promotion_applied': has_promotion,
                    }
                    if promotion_result['has_promotion']:
                        vals['amount_internet'] = internet_amount * (1 - (promotion_result['discount_percent'] / 100))
                        vals['amount_tv'] = tv_amount * (1 - (promotion_result['discount_percent'] / 100))
                        vals['amount_sop'] = sop_final * (1 - (promotion_result['discount_percent'] / 100))
                        vals['tax_911'] = tax_911_amount * (1 - (promotion_result['discount_percent'] / 100))
                        vals['tax_red_cross'] = tax_red_cross_amount * (
                                    1 - (promotion_result['discount_percent'] / 100))
                        final_total = service_total + service_iva + vals['tax_911'] + vals[
                            'tax_red_cross']
                        vals['amount_total'] = float_round(int(final_total), 2)
                    if sub.promotion_id and self.promotion_id.promo_type == 'disc' and self.final_total == 0:
                        vals.update({
                            'state': 'paid',
                            'payment_date': fields.Date.today()
                        })
                    # Agregar campos adicionales si hay promoción
                    if has_promotion:
                        vals.update({
                            'promotion_discount_percent': promotion_result['discount_percent'],
                            'promotion_discount_amount': promotion_result['discount_amount'],
                            'amount_before_promotion': promotion_result['original_amount'],
                        })
                    self.env['subscription.installment'].create(vals)

    def _calculate_billing_start_date(self):
        today = fields.Date.today()
        if self.quote_due_flag:
            today = today - relativedelta(months=self.quote_due)
        if self.promotion_id and self.promotion_id.month_free:
            end_of_month = today + relativedelta(day=31)
            days_to_month_end = (end_of_month - today).days
            # Si quedan más de 15 días del mes, facturar el próximo mes
            if days_to_month_end > 15:
                return today + relativedelta(months=1, day=1)
            else:
                # Si quedan 15 días o menos, facturar en dos meses
                return today + relativedelta(months=2, day=1)
        # si quedan más de 15 días, facturar este mes; si no, el próximo
        end_of_month = today + relativedelta(day=31)
        days_to_month_end = (end_of_month - today).days
        if days_to_month_end > 15:
            return today  # Facturar desde hoy
        else:
            return today + relativedelta(months=1, day=1)  # Facturar desde el próximo mes

    def _apply_promotion_discount_auto(self, base_amount, month_index):
        promotion = self.promotion_id
        discount_percentage = 0.0
        if promotion and promotion.promo_type == 'disc':
            # Mapear month_index directamente con los descuentos
            if month_index == 2:  # Primera cuota de servicio (200001)
                discount_percentage = promotion.first_discount
            elif month_index == 3:  # Segunda cuota de servicio (200002)
                discount_percentage = promotion.second_discount
            elif month_index == 4:  # Tercera cuota de servicio (200003)
                discount_percentage = promotion.third_discount
            elif month_index == 5:  # Cuarta cuota de servicio (200004)
                discount_percentage = promotion.fourth_discount
            elif month_index == 6:  # Quinta cuota de servicio (200005)
                discount_percentage = promotion.fifth_discount
            elif month_index == 7:  # Sexta cuota de servicio (200006)
                discount_percentage = promotion.sixth_discount

            if promotion.recurrent_discount:
                discount_percentage = promotion.recurrent_discount_percentage
        # Calcular descuento si aplica
        if discount_percentage == 0.0: return {'final_amount': base_amount, 'has_promotion': False,
                                               'discount_percent': 0.0}
        _logger.info(
            f"Aplicando descuento automático - Mes {month_index}: {discount_percentage} (formato decimal) sobre {base_amount}")
        discount_amount = base_amount * (discount_percentage/100)
        final_amount = base_amount - discount_amount
        return {
            'final_amount': final_amount,
            'has_promotion': True,
            'discount_percent': discount_percentage,  # Para mostrar como porcentaje en la UI
            'discount_amount': discount_amount,
            'original_amount': base_amount
        }

    def update_subsidy_months_count(self):
        """Actualizar contador de meses de subsidio pagados"""
        for record in self:
            if not record.quintil_flag:
                continue

            # Contar cuotas de servicio pagadas (excluyendo instalación)
            paid_service_installments = self.env['subscription.installment'].search_count([
                ('subscription_id', '=', record.id),
                ('state', '=', 'paid'),
                ('name', '!=', '100000'),  # Excluir instalación
                ('is_installation_fee', '=', False),
                ('is_overdue_fee', '=', False)  # Excluir moras
            ])

            # Actualizar contador
            record.subsidy_months = paid_service_installments + record.subsidy_months

            _logger.info(
                f"Suscripción {record.contract_number}: {paid_service_installments} cuotas pagadas de subsidio")

    def _record_display_name(self):
        """Controla cómo se muestran las órdenes en los Many2one"""
        result = {}
        for order in self:
            display = order.name
            if order.contract_number:
                display = f"{order.contract_number} - {order.name}"
            result[order.id] = display
        return result

    @api.depends('contract_date', 'end_date')
    def _compute_meses_diferencia(self):
        for record in self:
            if record.contract_date and record.end_date:
                diff = relativedelta(record.end_date, record.contract_date)
                record.duration = diff.years * 12 + diff.months
            else:
                record.duration = 0

    def display_message(self, title: str, message: str):
        self.env['bus.bus']._sendone(
            self.env.user.partner_id,
            'simple_notification',
            {
                'title': title,
                'message': message,
                'sticky': False,
                'type': 'success',
            }
        )

    def compute_advance_balance(self):
        """Busca pagos del cliente asociados al contrato (por referencia)
        que no estén conciliados, y devuelve el total como abono disponible."""
        for record in self:
            payments = self.env['account.payment'].search([
                ('partner_id', '=', record.partner_id.id),
                ('state', '=', 'posted'),
                ('contract_id', '=', record.id),
            ])
            advance_total = 0.0
            for pay in payments:
                receivable_lines = pay.line_ids.filtered(lambda l: l.account_id.account_type == 'asset_receivable')
                for line in receivable_lines:
                    unreconciled = abs(line.amount_residual)
                    if unreconciled > 0:
                        advance_total += unreconciled
            record.advance_balance =  round(advance_total,2)

    @api.depends('installment_ids', 'installment_ids.state' , 'installment_ids.amount_total')
    def compute_amount_total_due(self):
        """Saldo a fecha actual"""
        for record in self:
            amount_total_due = 0
            for installment in record.installment_ids.filtered(lambda x: x.due <= fields.Date.today() and
                                                                          x.state in ['pending' , 'mora']):
                amount_total_due += installment.amount_total
            record.amount_total_due = round(amount_total_due,2)

    # def _after_payment_automations(self):
    #     for rec in self:
    #         if rec.concept == "mensualidad" and rec.contract_id:
    #             sub = rec.contract_id.sudo()
    #             next_date = sub.recurring_next_date or fields.Date.context_today(self)
    #             next_date = fields.Date.add(next_date, months=1)
    #             sub.recurring_next_date = next_date
    #             try:
    #                 if getattr(sub, "stage_id", False) and getattr(sub.stage_id, "category", False) in ("closed", "lost"):
    #                     active_stage = self.env["sale.order.stage"].search([("category","=","progress")], limit=1)
    #                     if active_stage:
    #                         sub.stage_id = active_stage.id
    #             except Exception:
    #                 pass
    #             if sub.olt_service_id:
    #                 resp = self.env["smartolt.api"].enable_service(sub.olt_service_id, company=sub.company_id)
    #                 rec.smartolt_response = str(resp)
    #                 try:
    #                     sub.message_post(body=_("SmartOLT enable/unblock ejecutado: %s") % (rec.smartolt_response,))
    #                 except Exception:
    #                     pass
    #         if rec.concept == "tvbox" and rec.contract_id and rec.product_id:
    #             self._add_subscription_line(rec)
    #         if rec.concept == "traslado":
    #             self._create_fsm_or_task(rec)

    def _add_subscription_line(self, rec):
        try:
            rec.contract_id.write({
                "recurring_invoice_line_ids": [(0,0,{
                    "product_id": rec.product_id.id,
                    "quantity": rec.quantity or 1.0,
                    "price_unit": rec.price_unit or 0.0,
                })]
            })
            rec.contract_id.message_post(body=_("Se añadió TV Box a la suscripción desde caja."))
        except Exception as e:
            raise UserError(_("No se pudo añadir la línea de suscripción: %s") % e)

    def _create_fsm_or_task(self, rec):
        env = self.env
        ref = False
        try:

            Task = env["project.task"]
            vals = {
                "name": _("Traslado por cobro %s") % (rec.id,),
                "partner_id": rec.partner_id.id,
                "description": _("Servicio de traslado de equipo"),
            }
            if "is_fsm" in Task._fields:
                vals["is_fsm"] = True
            task = Task.create(vals)
            ref = f"project.task:{task.id}"
        except Exception as e:
            raise UserError(_("No se pudo crear la orden de traslado: %s") % e)
        rec.fsm_order_ref = ref
