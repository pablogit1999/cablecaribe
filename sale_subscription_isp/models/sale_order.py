# Copyright 2025 Manexware S.A.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
import logging
import calendar
import json
from odoo import tools
from markupsafe import Markup


from dateutil.relativedelta import relativedelta

from odoo import fields, models, api, _
from odoo.exceptions import UserError, ValidationError
from odoo.tools import float_round
from odoo.addons.smartolt_connector.models.connection import ConnectionSmartoltApi
from datetime import datetime
from datetime import timedelta



_logger = logging.getLogger(__name__)

def _safe_json(val):
    """Helper opcional para mostrar json bonito en el chatter."""
    try:
        return json.dumps(val, ensure_ascii=False, indent=2)
    except Exception:
        return tools.ustr(val)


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
    subsidy_months = fields.Integer(string="Meses de subsidio", related='partner_id.subsidy_months', store=True)
    subsidy_months_old = fields.Integer(string="Meses de subsidio anterior", related='partner_id.subsidy_months_old')
    total_subsidy_months = fields.Integer(string="Total de meses subsidio", related='partner_id.total_subsidy_months',
                                          help="Anterior y nuevo", store=True)

    def _get_plan_product(self, plan=None):
        if self:
            self.ensure_one()
            plan = plan or self.sale_plan_id
        if not plan:
            return self.env['product.product']
        return self.env['product.product'].search([('name', '=', plan.name)], limit=1)

    def _is_product_exonerated_for_partner(self, product):
        self.ensure_one()
        partner = self.partner_id
        return bool(
            partner
            and hasattr(partner, '_is_cabys_exoneration_allowed')
            and partner._is_cabys_exoneration_allowed(product=product)
        )

    def _get_effective_product_iva_rate(self, product, default_rate):
        self.ensure_one()
        if self.partner_id and hasattr(self.partner_id, '_get_effective_sale_iva_rate'):
            return self.partner_id._get_effective_sale_iva_rate(product, default_rate)
        return default_rate or 0.0

    def _get_plan_component_tax_kwargs(self, plan=None, partner=None):
        if self:
            self.ensure_one()
            partner = partner or self.partner_id
        internet_product = self._get_plan_product(plan)
        tv_product = self.env['product.product'].search([('default_code', '=', 'TV')], limit=1)
        sop_product = self.env['product.product'].search([('default_code', '=', 'SOPORTE')], limit=1)

        internet_tax_rate = internet_product.taxes_id[:1].amount if internet_product and internet_product.taxes_id else 0.0
        tv_tax_rate = tv_product.taxes_id[:1].amount if tv_product and tv_product.taxes_id else internet_tax_rate
        sop_tax_rate = sop_product.taxes_id[:1].amount if sop_product and sop_product.taxes_id else internet_tax_rate

        def is_exonerated(product):
            return bool(
                partner
                and hasattr(partner, '_is_cabys_exoneration_allowed')
                and partner._is_cabys_exoneration_allowed(product=product)
            )

        def get_effective_rate(product, default_rate):
            if partner and hasattr(partner, '_get_effective_sale_iva_rate'):
                return partner._get_effective_sale_iva_rate(product, default_rate)
            return default_rate or 0.0

        return {
            'exonerado': any([
                is_exonerated(internet_product),
                is_exonerated(tv_product),
                is_exonerated(sop_product),
            ]),
            'effective_tax_rate': get_effective_rate(internet_product, internet_tax_rate),
            'internet_tax_rate': internet_tax_rate,
            'tv_tax_rate': tv_tax_rate,
            'sop_tax_rate': sop_tax_rate,
            'effective_internet_tax_rate': get_effective_rate(internet_product, internet_tax_rate),
            'effective_tv_tax_rate': get_effective_rate(tv_product, tv_tax_rate),
            'effective_sop_tax_rate': get_effective_rate(sop_product, sop_tax_rate),
        }

    alert_flag = fields.Boolean(
        string='seleccionar quintil?',
        required=False)
    contract_conditions_edit = fields.Html(
        string="Editar Condiciones de Contrato de Internet",
        sanitize=False,
        default="""
        <div style="font-size:11px; line-height:1.3; margin-bottom:5px;">
            <strong>ALQUILER DE LÍNEA:</strong> ¢5,000<br/><br/>

            <strong>CÓDIGO PARA PAGO EN LÍNEA:</strong> {{contract_number}}<br/><br/>

            <strong>Próximo pago de mensualidad:</strong>
            Del 1 al 11 de ENERO ¢19800.
            (Tarifa incluye impuestos de Cruz Roja y 911),
            pagando ENERO.
            Si paga después del 11 de cada mes se cobra morosidad de ¢1200,
            ¢21000 (Tarifa incluye impuestos de Cruz Roja y 911)
            <br/><br/>

            <strong>PUNTOS DE PAGO:</strong>
            BANCO NACIONAL, BCR, BN SERVICIOS, TUCÁN, PALI,
            MAXI, MEGASUPER, SINPE MÓVIL 61968074
            (En el detalle debe colocar su código y enviar evidencia del pago realizado vía Whatsapp)
            <br/><br/>

            <strong>REPORTES AL:</strong>
            27687676 (Extensiones 101, 102, 116, 117)
            WHATSAPP 27687676 (mensaje de texto)
            <br/><br/>

            <strong>FACEBOOK:</strong> CABLE CARIBE C.R<br/><br/>

            <strong>LÍNEA GRATUITA:</strong> 800 2768306<br/><br/>

            <strong>Nota:</strong>
            Si su instalación sobrepasa los 150 m de cable de fibra,
            deberá asumir el pago del cable adicional por un costo de ¢60 el metro.<br/>
            En caso de desconexión del servicio, deberá devolver el equipo a la empresa.<br/>
            Este contrato no tiene cláusula de permanencia.<br/><br/>
            
            Para efectos de reclamos relacionados con futuras facturaciones o consultas sobre las mismas, se recomienda contar con respaldo físico de documentos de pagos realizados.
        </div>
        """
    )
    contract_conditions_rendered = fields.Html(
        string="Condiciones renderizadas",
        compute="_compute_contract_conditions_rendered",
        sanitize=False,
        store=False,
    )

    @api.depends('contract_conditions_edit', 'contract_number')
    def _compute_contract_conditions_rendered(self):
        for order in self:
            html = order.contract_conditions_edit or ''
            order.contract_conditions_rendered = html.replace(
                '{{contract_number}}',
                order.contract_number or ''
            )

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
    price_internet = fields.Monetary(string='Precio Internet', compute='calculate_price', store=True)
    price_tv = fields.Monetary(string='Precio TV', compute='calculate_price', store=True)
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
            ('13_to_cut', 'Por Cortar'),
            ('14_courtesy', 'Cortesía'),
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
    recurring_service_ids = fields.One2many(
        comodel_name='subscription.recurring.service',
        inverse_name='subscription_id',
        string='Servicios adicionales recurrentes',
    )
    description = fields.Text(string="Descripción")
    contract_date = fields.Date(string="Fecha de Contrato", tracking=True)

    olt = fields.Char(string="OLT")
    router = fields.Char(string="Router")
    nap = fields.Char(string="Nap")
    serial_no = fields.Char(string="Serial No")
    onu_serial_id = fields.Many2one('stock.lot')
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

    street = fields.Char(string='Calle', related='location_id.street', readonly=False)
    street2 = fields.Char(string='Calle 2', related='location_id.street2', readonly=False)
    zip = fields.Char(string='Código postal', change_default=True, related='location_id.zip', readonly=False)
    city = fields.Char(string='Ciudad', related='location_id.city', readonly=False)
    state_id = fields.Many2one("res.country.state", string='Provincia', ondelete='restrict',
                               domain="[('country_id', '=?', country_id)]", related='location_id.state_id', readonly=False, store=True)
    country_id = fields.Many2one('res.country', string='País', ondelete='restrict', related='location_id.country_id', readonly=False)
    country_code = fields.Char(related='country_id.code', string="Código País")
    county_id = fields.Many2one("res.country.county", string="Canton", related='location_id.county_id', readonly=False, store=True)
    district_id = fields.Many2one("res.country.district", string="District", related='location_id.district_id', readonly=False, store=True)
    neighborhood_id = fields.Many2one("res.country.neighborhood", string="Neighborhood", related='location_id.neighborhood_id', readonly=False, store=True)

    zone_id = fields.Many2one(
        comodel_name="res.partner.zone", string="Zona", help="Zona del contacto.", related="location_id.zone_id", readonly=False, store=True
    )

    neighborhood = fields.Char(string="Barrio", related="location_id.neighborhood", readonly=False)

    partner_latitude = fields.Float(string='Latitud', digits=(10, 7), tracking=True, related='location_id.partner_latitude', readonly=False)
    partner_longitude = fields.Float(string='Longitud', digits=(10, 7), tracking=True, related='location_id.partner_longitude', readonly=False)
    was_imported = fields.Boolean(
        string='Fue importado',
        required=False)
    advance_balance = fields.Monetary("Abonos", compute='compute_advance_balance')
    # location_id = fields.Many2one('res.partner', string='Ubicación')
    amount_total_plan = fields.Monetary('Total Plan', compute='calculate_price', store=True)
    amount_total_due = fields.Monetary('Total a pagar', compute='compute_amount_total_due')
    location_id = fields.Many2one('res.partner', compute='compute_location', string='Ubicación', store=True)
    dummy_compute_location = fields.Boolean('Calcular Ubicación')
    cut_date = fields.Date(string='Fecha de corte')
    reactivation_date = fields.Date(string='Fecha de reactivación')

    pon = fields.Char()
    catv = fields.Char()
    signals = fields.Char()
    u_outage = fields.Char()
    u_reconnection = fields.Char()
    onu_type = fields.Char()
    onu_state = fields.Char()
    is_onu_olt_cut = fields.Boolean(string='OLT Cortado', tracking=True)
    no_create_lote = fields.Boolean(string="No crear lote", default=False, help='campo técnico para el proceso de creación de lotes masivos')

    @api.depends('partner_id', 'contract_number', 'dummy_compute_location')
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
                        'zone_id': record.partner_id.zone_id.id if record.partner_id.zone_id else False,
                        'neighborhood': record.partner_id.neighborhood if record.partner_id.neighborhood else False,
                        'zip': record.partner_id.zip,
                        'state_id': record.partner_id.state_id.id if record.partner_id.state_id else False,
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

    def _create_order_line(self, smartolt_plan_id, plan_type='simple', quintil_flag=False, quintil_id=None, partner=None):
        plan_type_selected = plan_type
        product_id = self.env['product.product'].search([('name', '=', smartolt_plan_id.name)], limit=1)
        if not product_id:
            return None
        order_lines = []
        component_tax_kwargs = self._get_plan_component_tax_kwargs(smartolt_plan_id, partner=partner)
        prices = smartolt_plan_id._get_plan_price_dict(
            name=smartolt_plan_id.name,
            amount=smartolt_plan_id.amount,
            amount_duo=smartolt_plan_id.amount_duo,
            internet_percent=smartolt_plan_id.internet_percent,
            sop_percent=smartolt_plan_id.sop_percent,
            internet_percent_duo=smartolt_plan_id.internet_percent_duo,
            sop_percent_duo=smartolt_plan_id.sop_percent_duo,
            tv_percent=smartolt_plan_id.tv_percent,
            tv_percent_duo=smartolt_plan_id.tv_percent_duo,
            quintil_flag=quintil_flag,
            quintil_id=quintil_id,
            **component_tax_kwargs,
        )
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
                sop_price_unit = prices['simple']['sop_amount']
            elif plan_type_selected == 'simple':
                sop_price_unit = prices['simple']['sop_amount']
            else:
                sop_price_unit = prices['duo']['sop_amount_duo']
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
        for record in self:
            if not record.installment_ids:
                record.create_quotas()
            record.subscription_state = '9_to_install'
        return res

    def _get_recurring_services_for_date(self, service_date):
        self.ensure_one()
        if not service_date:
            return self.env['subscription.recurring.service']
        return self.recurring_service_ids.filtered(
            lambda line: line.active
            and line.start_date
            and line.start_date <= service_date
            and (not line.end_date or line.end_date >= service_date)
        )

    def _create_recurring_service_installments(self, start, end, due, month_index):
        self.ensure_one()
        lines = self._get_recurring_services_for_date(start)
        if not lines:
            return self.env['subscription.installment']

        tax_911_product = self.env['product.product'].search([('default_code', '=', '99')], limit=1)
        tax_red_cross_product = self.env['product.product'].search([('default_code', '=', '02')], limit=1)
        tax_911_rate = (tax_911_product.lst_price or 0.0) / 100.0
        tax_red_cross_rate = (tax_red_cross_product.lst_price or 0.0) / 100.0
        installments = self.env['subscription.installment']

        for idx, line in enumerate(lines, start=1):
            product = line.product_id
            base_amount = (line.quantity or 0.0) * (line.price_unit or 0.0)
            iva_rate = product.taxes_id[:1].amount if product.taxes_id else 0.0
            iva_rate = self._get_effective_product_iva_rate(product, iva_rate)
            tax_iva = base_amount * (iva_rate / 100.0)
            tax_911 = base_amount * tax_911_rate if line.include_911_tax else 0.0
            tax_red_cross = base_amount * tax_red_cross_rate if line.include_red_cross_tax else 0.0
            total = base_amount + tax_iva + tax_911 + tax_red_cross

            vals = {
                'name': f"5{start.strftime('%Y%m')}{str(idx).zfill(2)}",
                'subscription_id': self.id,
                'contract_number': self.contract_number,
                'partner_id': self.partner_id.id,
                'start': start,
                'end': end,
                'due': due,
                'month_index': month_index,
                'currency_id': self.company_id.currency_id.id,
                'amount_internet': 0.0,
                'amount_tv': 0.0,
                'amount_subsidy': 0.0,
                'amount_sop': base_amount,
                'tax_iva': tax_iva,
                'tax_911': tax_911,
                'tax_red_cross': tax_red_cross,
                'amount_total': float_round(int(total), 2),
                'product_id': product.id,
                'product_qty': line.quantity,
                'product_price': line.price_unit,
            }
            installments |= self.env['subscription.installment'].create(vals)
        return installments

    @api.depends('sale_plan_id' , 'plan_type')
    def calculate_price(self):
        for sub in self:
            plan = sub.sale_plan_id
            quintil_amount = sub.quintil_id.amount if sub.quintil_id else 0.0
            # Obtener tasa de IVA
            main_product = self.env['product.product'].search([('name', '=', plan.name)], limit=1)
            tax_rate = main_product.taxes_id[:1].amount if main_product.taxes_id else 13.0
            tax_multiplier = 1 + (tax_rate / 100)
            # Tipo de plan
            is_duo = sub.plan_type == 'duo'
            if is_duo:
                internet_percent = plan.internet_percent_duo
                tv_percent = plan.tv_percent_duo
                net_amount = plan.amount_duo
            else:
                internet_percent = plan.internet_percent
                tv_percent = plan.tv_percent
                net_amount = plan.amount

            # TV e Internet cálculo
            internet_amount = net_amount * (internet_percent / 100.0) / tax_multiplier
            tv_amount = net_amount * (tv_percent / 100.0) / tax_multiplier

            sub.price_internet = internet_amount
            sub.price_tv = tv_amount
            sub.amount_total_plan = net_amount

    def action_create_quotas(self):
        pass
        # self.create_month_quote(15000, "01/12/2025")

    def action_change_plan(self):
        for sub in self:
            plan = sub.sale_plan_id
            if not plan:
                continue

            comp = sub._get_service_components()
            if not comp:
                continue

            tax_rate = comp['tax_rate']
            internet_amount = comp['amount_internet']
            tv_amount = comp['amount_tv']
            sop_final = comp['amount_sop']
            tax_911_amount = comp['tax_911']
            tax_red_cross_amount = comp['tax_red_cross']
            service_base = comp['service_base']

            for line in sub.installment_ids.filtered(
                    lambda x: x.state in ['pending', 'upcoming'] and x.name.startswith('2')
            ):
                service_base_month = service_base

                promotion_result = sub._apply_promotion_discount_auto(service_base_month, line.month_index)
                service_total = promotion_result['final_amount']
                has_promotion = promotion_result['has_promotion']

                service_iva = comp['tax_iva']

                base_tax_911 = tax_911_amount
                base_tax_red_cross = tax_red_cross_amount

                final_total = service_total + service_iva + base_tax_911 + base_tax_red_cross

                vals = {
                    'subscription_id': sub.id,
                    'contract_number': sub.contract_number,
                    'partner_id': sub.partner_id.id,
                    'currency_id': sub.company_id.currency_id.id,
                    'amount_internet': internet_amount,
                    'amount_tv': tv_amount,
                    'amount_sop': sop_final,
                    'tax_iva': service_iva,
                    'tax_911': base_tax_911,
                    'tax_red_cross': base_tax_red_cross,
                    'amount_total': float_round(int(final_total), 2),
                    'promotion_applied': has_promotion,
                }

                if has_promotion:
                    discount_factor = (1 - (promotion_result['discount_percent'] / 100.0))
                    vals['amount_internet'] = internet_amount * discount_factor
                    vals['amount_tv'] = tv_amount * discount_factor
                    vals['amount_sop'] = sop_final * discount_factor
                    vals['tax_iva'] = comp['tax_iva'] * discount_factor
                    vals['tax_911'] = base_tax_911 * discount_factor
                    vals['tax_red_cross'] = base_tax_red_cross * discount_factor

                    final_total = service_total + vals['tax_iva'] + vals['tax_911'] + vals['tax_red_cross']
                    vals['amount_total'] = float_round(int(final_total), 2)

                if (sub.promotion_id
                        and sub.promotion_id.promo_type == 'disc'
                        and final_total == 0):
                    vals.update({
                        'state': 'paid',
                        'payment_date': fields.Date.today(),
                    })

                if has_promotion:
                    vals.update({
                        'promotion_discount_percent': promotion_result['discount_percent'],
                        'promotion_discount_amount': promotion_result['discount_amount'],
                        'amount_before_promotion': promotion_result['original_amount'],
                    })

                line.write(vals)

            # ---------------- SmartOLT (sin cambios de lógica) ----------------
            if not sub.serial_no:
                sub.message_post(body='Contrato sin serie no se pudo cambiar plan en SmartOLT')
                continue

            company = sub.company_id
            conn = ConnectionSmartoltApi(company.smartolt_url, company.smartolt_api_key)

            upload_speed_profile_name = sub.sale_plan_id.speed_profile_up.name
            download_speed_profile_name = sub.sale_plan_id.speed_profile_down.name

            json_data_authorize = conn.update_onu_speed_profiles(
                sub.serial_no,
                upload_speed_profile_name,
                download_speed_profile_name,
            )
            _logger.info("Respuesta authorize_onu: %s", json_data_authorize)

            if json_data_authorize.get('status') and json_data_authorize.get('response_code') == 'success':
                sub.message_post(body='Velocidad actualizada en SmartOLT')
            else:
                sub.message_post(body="No se actualizado la velocidad en SmartOLT, verifique los datos ingresados.")

            if sub.plan_type in ['tv', 'duo']:
                json_data_authorize = conn.enable_catv(sub.serial_no)
                if json_data_authorize.get('status') and json_data_authorize.get('response_code') == 'success':
                    sub.message_post(body='CATV activada en SmartOLT')
                else:
                    sub.message_post(body="Error activando CATV en SmartOLT")
            else:
                json_data_authorize = conn.disable_catv(sub.serial_no)
                if json_data_authorize.get('status') and json_data_authorize.get('response_code') == 'success':
                    sub.message_post(body='CATV desactivada en SmartOLT')
                else:
                    sub.message_post(body="Error desactivando CATV en SmartOLT")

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

    def action_add_extraordinary_quote(self):
        view = self.env.ref('sale_subscription_isp.view_subscription_extraordinary_quote_form')
        return {
            'type': 'ir.actions.act_window',
            'name': 'Mi formulario',
            'res_model': 'subscription.installment',
            'view_mode': 'form',
            'view_id': view.id,
            'target': 'new',  # o 'current'
            'context': {  # conservar contexto actual (opcional pero recomendado)
                'default_subscription_id': self.id,
                'default_name': '200000',
                'default_partner_id': self.partner_id.id,
                'default_contract_number': self.contract_number,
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
            # 1) Fecha de inicio de facturación
            start_date = sub._calculate_billing_start_date()

            # 2) Número de meses según quintil
            months_to_create_with_quintil = 37  # 1 instalación + 36 cuotas
            months_to_create_not_quintil = 13  # 1 instalación + 12 cuotas

            plan = sub.sale_plan_id
            if not plan:
                continue

            quintil_amount = sub.quintil_id.amount if sub.quintil_id else 0.0
            months_to_create = (
                months_to_create_with_quintil if quintil_amount > 0.0 else months_to_create_not_quintil
            )

            # 3) Componentes del plan (internet/tv/sop/impuestos) vía helpers
            comp = sub._get_service_components()
            if not comp:
                continue

            tax_rate = comp['tax_rate']
            internet_amount = comp['amount_internet']
            tv_amount = comp['amount_tv']
            sop_final = comp['amount_sop']  # SOP sin IVA
            tax_911_amount = comp['tax_911']
            tax_red_cross_amount = comp['tax_red_cross']
            service_base = comp['service_base']  # base sin IVA para promos

            # 4) Producto PASUB (instalación)
            pasub_product = self.env['product.product'].search([('default_code', '=', 'PASUB')], limit=1)
            tax_rate_pasub = pasub_product.taxes_id[:1].amount if pasub_product and pasub_product.taxes_id else 13.0
            tax_rate_pasub = sub._get_effective_product_iva_rate(pasub_product, tax_rate_pasub)
            pasub_price = pasub_product.list_price if pasub_product else 0.0
            pasub_price_tax = pasub_price * (tax_rate_pasub / 100.0)
            pasub_price_total = pasub_price + pasub_price_tax

            current_date = start_date

            for i in range(months_to_create):
                # Fechas de la cuota
                if i == 0:
                    start = current_date
                    end = start + relativedelta(day=31)
                    due = start + relativedelta(day=11)
                else:
                    if i == 1:
                        start = current_date
                    else:
                        start = current_date + relativedelta(months=i - 1)
                    start = start.replace(day=1)
                    end = start + relativedelta(day=31)
                    due = start.replace(day=11)

                month_index = i + 1

                # Código de cuota
                if month_index == 1:
                    installment_code = "100000"  # instalación
                else:
                    sequential_number = month_index - 1
                    installment_code = f"2{sequential_number:05d}"

                current_subsidy = (
                    quintil_amount if (sub.quintil_flag and month_index <= sub.subsidy_months) else 0.0
                )
                currency = sub.currency_id or sub.company_id.currency_id

                # ------------------------------
                #  PRIMERA CUOTA: INSTALACIÓN
                # ------------------------------
                if month_index == 1 and not sub.was_imported:
                    if sub.promotion_id and sub.promotion_id.promo_type == 'cort':
                        courtesy_percentage = sub.promotion_id.subs_discount
                        factor = 1 - (courtesy_percentage / 100.0)
                        final_total = pasub_price_total * factor
                        pasub_final = pasub_price * factor
                        tax_final = pasub_price_tax * factor
                    else:
                        final_total = pasub_price_total
                        pasub_final = pasub_price
                        tax_final = pasub_price_tax

                    vals = {
                        'name': installment_code,
                        'subscription_id': sub.id,
                        'contract_number': sub.contract_number,
                        'partner_id': sub.partner_id.id,
                        'start': fields.Date.context_today(self),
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
                        'amount_total': float_round(int(final_total), 2),
                        'promotion_applied': False,
                    }

                    if (sub.promotion_id
                            and sub.promotion_id.promo_type == 'cort'
                            and sub.promotion_id.subs_discount == 100):
                        vals.update({
                            'state': 'paid',
                            'payment_date': fields.Date.today(),
                        })

                    self.env['subscription.installment'].create(vals)

                # ------------------------------
                #  CUOTAS DE SERVICIO MENSUAL
                # ------------------------------
                if month_index > 1:
                    # Base de servicio sin IVA (internet + tv + sop)
                    service_base_month = service_base

                    promotion_result = sub._apply_promotion_discount_auto(service_base_month, month_index)
                    service_total = promotion_result['final_amount']
                    has_promotion = promotion_result['has_promotion']

                    service_iva = comp['tax_iva']

                    base_tax_911 = tax_911_amount
                    base_tax_red_cross = tax_red_cross_amount

                    final_total = service_total + service_iva + base_tax_911 + base_tax_red_cross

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
                        'tax_911': base_tax_911,
                        'tax_red_cross': base_tax_red_cross,
                        'amount_total': float_round(int(final_total), 2),
                        'promotion_applied': has_promotion,
                    }
                    # if start > fields.Date.context_today(self):
                    #     vals.update({'state': 'upcoming'})

                    if has_promotion:
                        discount_factor = (1 - (promotion_result['discount_percent'] / 100.0))

                        vals['amount_internet'] = internet_amount * discount_factor
                        vals['amount_tv'] = tv_amount * discount_factor
                        vals['amount_sop'] = sop_final * discount_factor
                        vals['tax_iva'] = comp['tax_iva'] * discount_factor
                        vals['tax_911'] = base_tax_911 * discount_factor
                        vals['tax_red_cross'] = base_tax_red_cross * discount_factor

                        final_total = service_total + vals['tax_iva'] + vals['tax_911'] + vals['tax_red_cross']
                        vals['amount_total'] = float_round(int(final_total), 2)

                    if (sub.promotion_id
                            and sub.promotion_id.promo_type == 'disc'
                            and final_total == 0):
                        vals.update({
                            'state': 'paid',
                            'payment_date': fields.Date.today(),
                        })

                    if has_promotion:
                        vals.update({
                            'promotion_discount_percent': promotion_result['discount_percent'],
                            'promotion_discount_amount': promotion_result['discount_amount'],
                            'amount_before_promotion': promotion_result['original_amount'],
                        })

                    quote = self.env['subscription.installment'].create(vals)
                    sub._create_recurring_service_installments(start, end, due, month_index)
                    # if start > fields.Date.context_today(self):
                    #     quote.write({'state': 'upcoming'})

    def _calculate_billing_start_date(self):
        today = fields.Date.context_today(self)
        if self.quote_due_flag:
            today = today - relativedelta(months=self.quote_due)
        if self.promotion_id and self.promotion_id.month_free:
            end_of_month = today + relativedelta(day=31)
            days_to_month_end = (end_of_month - today).days
            # Si quedan más de 15 días del mes, facturar el próximo mes
            # if days_to_month_end > 15:
            #     return today + relativedelta(months=1, day=1)
            # else:
            #     # Si quedan 15 días o menos, facturar en dos meses
            # return today + relativedelta(months=2, day=1)
            return today + relativedelta(months=1, day=1)
        # si quedan más de 15 días, facturar este mes; si no, el próximo
        end_of_month = today + relativedelta(day=31)
        days_to_month_end = (end_of_month - today).days
        # if days_to_month_end > 15:
        #     return today  # Facturar desde hoy
        # else:
        #     return today + relativedelta(months=1, day=1)  # Facturar desde el próximo mes
        return today + relativedelta(months=1, day=1)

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
            # Contar cuotas de servicio pagadas (excluyendo instalación)
            paid_service_installments = self.env['subscription.installment'].search_count([
                ('subscription_id', '=', record.id),
                ('state', '=', 'paid'),
                ('name', 'like', '2%'),  # Excluir instalación
                ('is_installation_fee', '=', False),
                ('is_overdue_fee', '=', False),
                ('paid_with_quintil', '=', True)# Excluir moras
            ])
            # Actualizar contador
            record.partner_id.subsidy_months = paid_service_installments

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
            for installment in record.installment_ids.filtered(lambda x: x.start <= fields.Date.context_today(self) and
                                                                         x.state in ['pending' , 'mora']):
                amount_total_due += installment.amount_total
            record.amount_total_due = round(amount_total_due,2)

    def action_open_service_orders(self):
        """Abrir la vista tree de todas las órdenes de servicio."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Órdenes de servicio',
            'res_model': 'project.task',  # Modelo de las órdenes de servicio
            'view_mode': 'tree,form',
            'target': 'current',
            'domain': [('contract_id', '=', self.id)],        }

    def action_create_lote(self):
        pass


    def action_full_status(self):
        for sub in self:
            company = sub.company_id
            conn = ConnectionSmartoltApi(company.smartolt_url, company.smartolt_api_key)
            json_data= conn.get_onu_full_status_info(self.serial_no)
            if json_data and json_data['response_code'] == 'success':
                data = json_data['data']['full_status_json']
                signals =  data.get('Optical status',False)
                if signals:
                    sub.signals = f"{signals['OLT Rx']} / {signals['ONU Rx']}"
                catv = data['ONU CATV port']
                sub.catv = f"{catv['State']}"
                details = data.get('ONU details',False)
                if details:
                    sub.onu_type = details['Type']
                    sub.pon = details['Current channel']
                    sub.onu_state = f"{details['Phase state']} / {details['Online Duration']}"
                history = data.get('History',False)
                if history:
                    last_key = next(reversed(history))
                    last_value = history[last_key]
                    sub.u_reconnection = last_value['Auth at']
                    sub.u_outage = last_value['Offline at']
            json_data = conn.get_onu_details(self.serial_no)
            if json_data and json_data['response_code'] == 'success':
                if json_data['data'].get('onu_details', False):
                    sub.ips = json_data['data']['onu_details']['ip_address']
                    sub.olt = json_data['data']['onu_details']['olt_name']
                    sub.vlan = json_data['data']['onu_details']['vlan']

    def action_activate_dhcp(self):
        for record in self:
            company = record.company_id
            conn = ConnectionSmartoltApi(company.smartolt_url, company.smartolt_api_key)
            json_data = conn.set_onu_wan_mode_dhcp(self.serial_no)
            json_data = conn.set_onu_mgmt_ip_dhcp(self.serial_no, 25)
            print(json_data)
            json_data = conn.enable_tr069(self.serial_no, 'SmartOLT')
            print(json_data)


    # ------------------------------------------------------------------
    # HELPER 1: obtener price_dict del plan usando los datos del contrato
    # ------------------------------------------------------------------
    def _get_plan_price_for_subscription(self):
        """Llama a smartolt.plan._get_plan_price_dict usando los datos del plan
        y el quintil de esta suscripción."""
        self.ensure_one()
        plan = self.sale_plan_id
        if not plan:
            return {}

        return self.env['smartolt.plan']._get_plan_price_dict(
            name=plan.name,
            amount=plan.amount,
            amount_duo=plan.amount_duo,
            internet_percent=plan.internet_percent,
            sop_percent=plan.sop_percent,
            internet_percent_duo=plan.internet_percent_duo,
            sop_percent_duo=plan.sop_percent_duo,
            tv_percent=plan.tv_percent,
            tv_percent_duo=plan.tv_percent_duo,
            quintil_flag=self.quintil_flag,
            quintil_id=self.quintil_id,
            **self._get_plan_component_tax_kwargs(plan),
        )

    # ------------------------------------------------------------------
    # HELPER 2: normalizar componentes de servicio para cuotas
    # ------------------------------------------------------------------
    def _get_service_components(self):
        """
        Devuelve los componentes de precio del servicio (sin instalación PASUB),
        ya listos para usarse en create_quotas / action_change_plan.

        Retorna:
        {
            'tax_rate': ...,
            'amount_tv': ...,
            'amount_internet': ...,
            'amount_sop': ... (SOP sin IVA),
            'amount_sop_with_taxes': ... (SOP con IVA),
            'tax_iva': ... (IVA sobre el servicio),
            'tax_911': ...,
            'tax_red_cross': ...,
            'service_base': ... (base sin IVA para promos),
        }
        """
        self.ensure_one()

        price_dict = self._get_plan_price_for_subscription()
        if not price_dict:
            return {}

        plan_type = self.plan_type or 'simple'

        # Normalizamos simple vs dúo usando el helper del plan
        breakdown = self.env['smartolt.plan']._get_plan_breakdown_from_dict(
            price_dict, plan_type
        )
        tax_rate = price_dict.get('tax_rate', 13.0)

        # Tomamos subtotal + plan_amount para derivar SOP sin IVA y base
        if plan_type in ('tv', 'simple'):
            simple = price_dict.get('simple', {}) or {}
            subtotal = simple.get('subtotal', 0.0)  # internet + tv + sop_sin_iva
            plan_amount = simple.get('plan_amount', 0.0)  # internet + tv
        else:
            duo = price_dict.get('duo', {}) or {}
            subtotal = duo.get('subtotal_duo', 0.0)
            plan_amount = duo.get('plan_amount_duo', 0.0)

        sop_without_tax = subtotal - plan_amount  # sop sin IVA
        service_base = subtotal  # internet + tv + sop sin IVA

        tax_911 = breakdown.get('tax_911', 0.0)
        tax_red_cross = breakdown.get('tax_red_cross', 0.0)

        # TV only: no 911 ni Cruz Roja
        if plan_type == 'tv':
            tax_911 = 0.0
            tax_red_cross = 0.0

        return {
            'tax_rate': tax_rate,
            'amount_tv': breakdown.get('amount_tv', 0.0),
            'amount_internet': breakdown.get('amount_internet', 0.0),
            'amount_sop': sop_without_tax,
            'amount_sop_with_taxes': breakdown.get('amount_sop_with_taxes', 0.0),
            'tax_iva': breakdown.get('tax_iva', 0.0),  # IVA sobre el servicio total
            'tax_911': tax_911,
            'tax_red_cross': tax_red_cross,
            'service_base': service_base,
        }

    def create_month_quote(self, value, date_str, quintil_flag=False, quintil_id=None):
        plan_id = self.sale_plan_id
        date = datetime.strptime(date_str, "%d/%m/%Y").date()

        start = date.replace(day=1)
        end = start + relativedelta(day=31)
        due = start.replace(day=11)
        price_dict = plan_id._get_plan_price_dict(
            name=plan_id.name,
            amount=value,
            amount_duo=value,
            internet_percent=plan_id.internet_percent,
            sop_percent=plan_id.sop_percent,
            internet_percent_duo=plan_id.internet_percent_duo,
            sop_percent_duo=plan_id.sop_percent_duo,
            tv_percent=plan_id.tv_percent,
            tv_percent_duo=plan_id.tv_percent_duo,
            quintil_flag=quintil_flag,
            quintil_id=quintil_id,
            **self._get_plan_component_tax_kwargs(plan_id),
        )
        if self.plan_type in ['tv', 'simple']:
            amount_tv = price_dict['simple']['tv_amount']
            amount_internet = price_dict['simple']['internet_amount']
            amount_sop = price_dict['simple']['sop_amount']
            tax_iva = price_dict['simple']['iva']
            tax_911 = price_dict['simple']['amount_911']
            tax_red_cross = price_dict['simple']['amount_red_cross']
            amount_total = price_dict['simple']['total']
            subtotal = price_dict['simple']['subtotal']
        else:
            amount_tv = price_dict['duo']['tv_amount_duo']
            amount_internet = price_dict['duo']['internet_amount_duo']
            amount_sop = price_dict['duo']['sop_amount_duo']
            tax_iva = price_dict['duo']['iva_duo']
            tax_911 = price_dict['duo']['amount_911_duo']
            tax_red_cross = price_dict['duo']['amount_red_cross_duo']
            amount_total = price_dict['duo']['total_duo']
            subtotal = price_dict['duo']['subtotal_duo']
        date_str_number = date.strftime("%Y%m%d")
        vals = {
            'name': f"20{date_str_number}",
            'subscription_id': self.id,
            'contract_number': self.contract_number,
            'partner_id': self.partner_id.id,
            'start': start,
            'end': end,
            'due': due,
            'month_index': 0,
            'currency_id': self.company_id.currency_id.id,
            'amount_internet': amount_internet,
            'amount_tv': amount_tv,
            'amount_subsidy': 0,
            'amount_sop': amount_sop,
            'tax_iva': tax_iva,
            'tax_911': tax_911,
            'tax_red_cross': tax_red_cross,
            'amount_total': float_round(int(amount_total), 2),
        }
        promotion_result = self._apply_promotion_discount_auto(subtotal, 0)
        service_total = promotion_result['final_amount']
        has_promotion = promotion_result['has_promotion']
        if has_promotion:
            discount_factor = (1 - (promotion_result['discount_percent'] / 100.0))
            vals['amount_internet'] = amount_internet * discount_factor
            vals['amount_tv'] = amount_tv * discount_factor
            vals['amount_sop'] = amount_sop * discount_factor
            vals['tax_911'] = tax_911 * discount_factor
            vals['tax_red_cross'] = tax_red_cross * discount_factor
            vals['tax_iva'] = tax_iva * discount_factor

            final_total = service_total + vals['tax_iva'] + vals['tax_911'] + vals['tax_red_cross']
            vals['amount_total'] = float_round(int(final_total), 2)

            if (self.promotion_id
                    and self.promotion_id.promo_type == 'disc'
                    and final_total == 0):
                vals.update({
                    'state': 'paid',
                    'payment_date': fields.Date.today(),
                })

            if has_promotion:
                vals.update({
                    'promotion_discount_percent': promotion_result['discount_percent'],
                    'promotion_discount_amount': promotion_result['discount_amount'],
                    'amount_before_promotion': promotion_result['original_amount'],
                })

        quote = self.env['subscription.installment'].create(vals)
        self._create_recurring_service_installments(start, end, due, 0)
        return quote



    def create_next_quotes_per_contrat(self):
        self.create_next_quotes(6)

    def create_next_quotes(self, number=12):
        """Genera `number` cuotas a partir del mes siguiente
        a la última cuota cuyo name empieza con '20'.
        Si no hay cuotas, empieza desde el mes siguiente al actual.
        """
        for sub in self:
            # Obtener la fecha de inicio de la última cuota '20xxxxx'
            next_date_quote = sub.get_next_date_quote()

            # Generar `number` cuotas mes a mes
            for i in range(number):
                sub.create_month_quote(
                    sub.amount_total_plan,  # o sub.amount_total_plan si prefieres
                    next_date_quote.strftime("%d/%m/%Y"),
                    sub.quintil_flag,
                    sub.quintil_id
                )
                # Avanzar al mes siguiente
                next_date_quote = next_date_quote + relativedelta(months=1)

        return True

    def get_next_date_quote(self):
        for sub in self:
            # Buscar la última cuota válida cuyo nombre empiece con "20"
            last_installment = self.env['subscription.installment'].search(
                [
                    ('subscription_id', '=', sub.id),
                    ('name', 'like', '2%'),
                ],
                order='start desc, id desc',
                limit=1,
            )
            today = fields.Date.context_today(self)

            if last_installment:
                last_date = last_installment.start

                # Comparación por mes y año
                last_year_month = (last_date.year, last_date.month)
                current_year_month = (today.year, today.month)

                if last_year_month < current_year_month:
                    # Última cuota está atrasada → usar primer día del mes actual
                    start_date = today.replace(day=1)

                elif last_year_month == current_year_month:
                    # Última cuota es del mismo mes → usar primer día del mes siguiente
                    start_date = today.replace(day=1) + relativedelta(months=1)

                else:
                    # Última cuota está en un mes futuro → usar la fecha de la última cuota
                    start_date = last_date.replace(day=1) + relativedelta(months=1)
            else:
                # No existe ninguna cuota → usar fecha actual
                # start_date = today + relativedelta(months=1, day=1)
                # ahora que creee la ultima cuota a partir del mes actual, antes no estaba asi por la migración porque se
                # suponia que los que no tenian cuotas habian pagado el mes actual
                start_date = today

            return start_date  # ← retorna la fecha basada en START

        return False

    def _can_reactivate_service(self):
        """Devuelve True si se puede reactivar el servicio según la regla:
        - Si no hay cuotas mensuales pendientes -> True
        - Si hay cuotas mensuales pendientes:
            * Tomar la más antigua
            * Si hoy <= (fecha_cuota + 1 mes + duration_days) -> True
            * Si hoy >  (fecha_cuota + 1 mes + duration_days) -> False
        """
        self.ensure_one()
        today = fields.Date.context_today(self)
        duration = int(self.cutting_days - 1 or 0)

        # Solo cuotas mensuales pendientes (ignorar 'CUOTA DE MORA')
        pending_monthly = self.installment_ids.filtered(
            lambda i: i.state in ('pending', 'mora')
                      and i.name.startswith('2')  # ajusta al nombre real de tu campo
        ).sorted(key='start')

        # Si ya no hay cuotas mensuales pendientes -> reactivar
        if not pending_monthly:
            return True

        # Tomar la cuota mensual más antigua pendiente
        oldest = pending_monthly[0]
        limit_date = oldest.start + relativedelta(months=1, days=duration)

        # True = se puede reactivar, False = no se debe reactivar
        return today < limit_date

    def _get_installments_to_cut(self, date=False):
        """
        Devuelve todas las cuotas (subscription.installment) que deberían estar cortadas
        según la regla:
        - Solo cuotas en estado 'pending' o 'mora'
        - Solo cuotas mensuales (name empieza con '20...' u otro patrón que uses)
        - Se consideran 'para cortar' si: hoy > (start + 1 mes + cutting_days)
        """
        today = fields.Date.context_today(self)

        if date:
            today = date

        installments_to_cut = self.env['subscription.installment']

        orders = self.search([('subscription_state', 'in', ['3_progress'])])
        for order in orders:
            duration = int(order.cutting_days or 0)

            # Cuotas mensuales pendientes/mora de este contrato
            pending_monthly = order.installment_ids.filtered(
                lambda i: i.state in ('pending', 'mora')
                          # and i.name.startswith('2')  # ajusta si el nombre cambia
                          and i.start
            )

            # Filtrar las que ya superaron la fecha límite
            to_cut = pending_monthly.filtered(
                lambda i: today >= (i.start.replace(day=1) + relativedelta(months=1, days=duration - 1))
            )

            installments_to_cut |= to_cut

        return installments_to_cut

    def mass_cut_service(self):
        subscriptions = self._get_installments_to_cut().mapped('subscription_id')
        base = fields.Datetime.now()
        spacing_seconds = 9  # ~900/h aprox (3600/4)
        for i, subscription in enumerate(subscriptions):
            eta = base + timedelta(seconds=i * spacing_seconds)
            subscription.with_delay(eta=eta).action_set_subscription_state_cut()


    def mass_cut_service_in_olt(self):
        subscriptions = self.search([('subscription_state', 'in', ['8_cut']), ('is_onu_olt_cut','=', False)])
        for subscription in subscriptions:
            subscription.with_delay().action_set_subscription_state_cut()

    def mass_create_quote(self):
        today = fields.Date.context_today(self)
        next_month = today + relativedelta(months=1)
        first_day = next_month.replace(day=1)
        last_day = next_month + relativedelta(day=31)
        subscriptions_in_progress = self.search([('subscription_state', 'in', ['3_progress'])])
        subscriptions_without_quote = self.env['sale.order']
        INSTALLMENTS = self.env['subscription.installment']
        for sub in subscriptions_in_progress:
            installments = INSTALLMENTS.search([('subscription_id', '=', sub.id), ('start', '>=', first_day), ('start', '<=', last_day)])
            if installments:
                continue
            else:
                subscriptions_without_quote |= sub
        for subscription in subscriptions_without_quote:
            subscription.create_next_quotes(3)

    def mass_set_quote_state(self):
        today = fields.Date.context_today(self)
        first_day = today.replace(day=1)
        last_day = today + relativedelta(day=31)
        subscriptions_in_progress = self.search([('subscription_state', 'in', ['3_progress'])])
        INSTALLMENTS = self.env['subscription.installment']
        for sub in subscriptions_in_progress:
            installments = INSTALLMENTS.search([('subscription_id', '=', sub.id), ('start', '>=', first_day), ('start', '<=', last_day),
                                                ('state', '=' ,'upcoming')])
            installments.write({'state':'pending'})



    def action_set_subscription_state_progress(self):
        """3_progress"""
        for order in self:
            if order.subscription_state in ['8_cut', '10_to_reinstall', '11_removed']:
                order.reactivate_contract_and_recompute_installments()
            order.subscription_state = '3_progress'
            company = self.company_id or self.env.company
            conn = ConnectionSmartoltApi(
                company.smartolt_url,
                company.smartolt_api_key
            )
            try:
                serial = False
                if order.onu_serial_id:
                    serial = order.onu_serial_id.name
                if order.serial_no:
                    serial = order.serial_no
                if not serial:
                    order.message_post(body="No hay ONU en el contrato para ejecutar comando en SmartOLT")
                json_data = conn.enable_onu(serial)
                message = ''
                if json_data.get('status') and json_data.get('response_code') == 'success':
                    message += _('🟢 ONU habilitada correctamente.\n\n')
                    message += json.dumps(json_data['data']['response'], indent=2, ensure_ascii=False)
                    order.activated = True
                    order.is_onu_olt_cut = False
                    order.reactivation_date = fields.Date.context_today(order)
                    order.message_post(body=message)
                else:
                    message += _('⚠️ Error al habilitar ONU:\n\n')
                    message += json.dumps(json_data, indent=2, ensure_ascii=False)
                    order.message_post(body=message)
                if order.plan_type in ['tv', 'duo']:
                    json_data_authorize = conn.enable_catv(serial)
                    if json_data_authorize.get('status') and json_data_authorize.get(
                            'response_code') == 'success':
                        order.message_post(body='CATV activada en SmartOLT')
                    else:
                        order.message_post(body="Error activando CATV en SmartOLT")
                else:
                    json_data_authorize = conn.disable_catv(serial)
                    if json_data_authorize.get('status') and json_data_authorize.get(
                            'response_code') == 'success':
                        order.message_post(body='CATV desactivada en SmartOLT')
                    else:
                        self.message_post(body="Error desactivando CATV en SmartOLT")
            except Exception as e:
                message = _("Ocurrió un error al habilitar la ONU:\n%s") % str(e)
                order.message_post(body=message)
                _logger.exception("Error habilitando ONU para %s %s", order.display_name, message)


    def action_set_subscription_state_cut(self):
        """8_cut"""
        for order in self:
            company = self.company_id or self.env.company
            order.subscription_state = '8_cut'
            order.cut_date = fields.Date.context_today(self)
            order.set_current_installment_amount_by_cutoff_date()
            conn = ConnectionSmartoltApi(company.smartolt_url, company.smartolt_api_key)
            serial = False
            if order.onu_serial_id:
                serial = order.onu_serial_id.name
            if order.serial_no:
                serial = order.serial_no
            if not serial:
                order.message_post(body="No hay ONU en el contrato para ejecutar comando en SmartOLT")
            if serial:
                json_data_authorize = conn.disable_catv(serial)
                if json_data_authorize.get('status') and json_data_authorize.get(
                        'response_code') == 'success':
                    order.message_post(body='CATV desactivada en SmartOLT')
                else:
                    order.message_post(body="Error desactivando CATV en SmartOLT")

                json_data = conn.disable_onu(serial)
                if json_data.get('status') and json_data.get('response_code') == 'success':
                    order.message_post(body='Corte realizado con éxito en SmartOLT')
                    order.is_onu_olt_cut = True
                    order.activated = False
                else:
                    error_msg = (
                            json_data.get('message')
                            or json_data.get('error')
                            or _safe_json(json_data)
                    )
                    order.message_post(
                        body=Markup(_(
                            "No se pudo cortar la ONU %(onu)s en SmartOLT.<br/>"
                            "<b>Mensaje:</b> %(msg)s<br/><br/>"
                            "<b>Respuesta completa:</b><br/><pre>%(resp)s</pre>"
                        ) % {
                                 'onu': serial,
                                 'msg': tools.ustr(error_msg),
                                 'resp': _safe_json(json_data),
                             }
                    ))
                    order.message_post(body="Error en corte en SmartOLT")

    def set_current_installment_amount_by_cutoff_date(self, used_days=None, today=None):
        """
        Busca la cuota del mes actual y recalcula su valor:
        (Tarifa / días del mes) * días usados del mes

        :param used_days: int -> días usados en el mes (si None, se calcula como día actual del mes)
        :param today: date -> permite pruebas (si None, usa context_today)
        """
        for rec in self:
            # Fecha "hoy" respetando timezone/context
            today = today or fields.Date.context_today(rec)

            # Primer y último día del mes actual
            first_day = today.replace(day=1)
            last_day = today.replace(day=calendar.monthrange(today.year, today.month)[1])

            days_in_month = (last_day - first_day).days + 1  # 28..31

            # Días usados: si no te lo pasan, por defecto día del mes (ej: si hoy es 19 => 19 días usados)
            used_days_calc = used_days if used_days is not None else today.day
            used_days_calc = max(0, min(used_days_calc, days_in_month))  # clamp

            # 1) Buscar la cuota del mes actual
            # Ajusta: installment_model, campos de relación y fecha
            installment = self.env["subscription.installment"].search([
                ("subscription_id", "=", rec.id),  # ajusta relación
                ("start", ">=", first_day),  # ajusta campo fecha (date/start_date)
                ("start", "<=", last_day),
                ('name', 'like', '2%'),
                # opcional: excluir canceladas
                ("state", "in", ["pending","mora"]),
            ], limit=1, order="start asc")

            # >>> AQUI: cancelar todas las cuotas futuras <<<
            future_installments = self.env["subscription.installment"].search([
                ("subscription_id", "=", rec.id),
                ("start", ">", last_day),
                ("state", "not in", ["cancelled", "paid"]),
            ])
            if future_installments:
                future_installments.write({"state": "cancelled"})
            # <<< FIN >>>

            if not installment:
                continue

            # 2) Tarifa base (ajusta al campo real)
            tarifa = rec.amount_total_plan  # o rec.recurring_monthly / rec.plan_id.price / etc.

            # Evitar división por cero
            if not days_in_month:
                continue

            # 3) Fórmula
            new_amount = (tarifa / days_in_month) * used_days_calc

            # 4) Guardar
            # installment.write({
            #     "adjust_amount": new_amount,
            # })
            # installment._onchange_amount_total()



            # Mensaje en el chatter
            month_name = today.strftime("%B %Y")
            old_amount = installment.amount_total
            rec.message_post(
                body=Markup(
                    _(
                        "<b>Cuota actualizada</b><br/>"
                        "La cuota del mes <b>%s</b> fue recalculada por corte.<br/>"
                        "<ul>"
                        "<li>Tarifa mensual: <b>%.2f</b></li>"
                        "<li>Días del mes: <b>%s</b></li>"
                        "<li>Días usados: <b>%s</b></li>"
                        "<li>Valor anterior: <b>%.2f</b></li>"
                        "<li>Nuevo valor: <b>%.2f</b></li>"
                        "</ul>"
                    ) % (
                        month_name.capitalize(),
                        tarifa,
                        days_in_month,
                        used_days_calc,
                        old_amount,
                        new_amount,
                    )
                )
            )

    def reactivate_contract_and_recompute_installments(self):
        """
        Reactivación:
        1) Cancela cuotas de meses en pausa (meses completos anteriores al mes actual).
        2) Recalcula la cuota del mes actual por días restantes desde hoy.
        3) Deja un message_post descriptivo (sin HTML).
        """
        for order in self:
            today = fields.Date.context_today(order)
            first_day_month = today.replace(day=1)
            last_day_month = today + relativedelta(day=31)
            days_in_month = calendar.monthrange(today.year, today.month)[1]
            days_remaining = days_in_month - (today.day - 1)  # incluye hoy

            # 1) Determinar tarifa mensual base (ajusta: amount_total, recurring_monthly, etc.)
            monthly_rate = order.amount_total  # <-- AJUSTAR a tu campo real de tarifa mensual

            current_inst = self.env["subscription.installment"].search([
                ("subscription_id", "=", order.id),  # ajusta relación
                ("start", ">=", first_day_month),  # ajusta campo fecha (date/start_date)
                ("start", "<=", last_day_month),
                ('name', 'like', '2%'),
                ("state", "in", ["pending", "mora", "upcoming", "cancelled"]),
            ], limit=1, order="start asc")

            # Reactivar cuotas futuras que fueron canceladas por el corte.
            future_installments = self.env["subscription.installment"].search([
                ("subscription_id", "=", order.id),
                ("start", ">", last_day_month),
                ("state", "in", ["cancelled"]),
            ])
            if future_installments:
                future_installments.write({"state": "upcoming"})

            # 3) Cancelar meses en pausa (meses completos antes del mes actual)
            #    Tomamos la "última cuota activa/pagada" como referencia.
            #    Si tienes un campo suspension_date / paused_from, úsalo en lugar de esto.
            last_valid_inst = self.env["subscription.installment"].search([
                ("subscription_id", "=", order.id),
                ('start', '<', first_day_month),
                ('state', 'in', ['upcoming']),  # <-- AJUSTA estados válidos
            ], order='start desc', limit=1)


            # Mes desde el cual empezar a cancelar (mes siguiente al último válido)
            cancel_from = None
            if last_valid_inst:
                cancel_from = last_valid_inst.start + relativedelta(months=1, day=1)
            else:
                # Si no hay historial, podrías no cancelar nada o cancelar desde el inicio del contrato.
                # Mejor: no cancelar nada aquí.
                cancel_from = None

            cancel_to = first_day_month + relativedelta(months=-1, day=1)  # primer día del mes anterior

            canceled_count = 0
            if cancel_from and cancel_from <= cancel_to:
                to_cancel = self.env["subscription.installment"].search([
                    ("subscription_id", "=", order.id),
                    ('start', '>=', cancel_from),
                    ('start', '<=', cancel_to + relativedelta(day=31)),
                    ('state', 'not in', ('paid', 'pending', 'mora')),  # no tocar pagadas ni ya canceladas
                ])
                # OJO: si necesitas cancelar incluso 'draft', inclúyelos igual.
                to_cancel.write({'state': 'cancelled'})
                canceled_count = len(to_cancel)

            # 4) Recalcular mes actual por días restantes
            if (
                    current_inst
                    and current_inst.start.year == today.year
                    and current_inst.start.month == today.month
                    and current_inst.start <= today
            ):
                new_amount = monthly_rate
            else:
                new_amount = (monthly_rate / days_in_month) * days_remaining

            # Redondeo (ajusta a la moneda)
            currency = order.currency_id
            new_amount = currency.round(new_amount)
            old_amount = current_inst.amount_total if current_inst else 0.0

            if current_inst and current_inst.state in ("cancelled", "upcoming"):
                current_inst.write({"state": "pending"})

            # if current_inst:
            #     old_amount = current_inst.amount_total
            #     current_inst.write({
            #         'adjust_amount': new_amount,
            #     })
            #     current_inst._onchange_amount_total()
            # else:
            # if order.subscription_state != '3_progress':
            #
            #     # Si no existe la cuota del mes actual, la creas
            #     quote = order.create_month_quote(
            #         order.amount_total_plan,  # o sub.amount_total_plan si prefieres
            #         today.strftime("%d/%m/%Y"),
            #         order.quintil_flag,
            #         order.quintil_id
            #     )
            #     new_amount = (monthly_rate / days_in_month) * days_remaining
            #     quote.write({
            #         'installment_observation': 'CUOTA MENSUAL PROPORCIONAL',
            #         'start': today,
            #         'adjust_amount': new_amount,
            #         'state': 'mora',
            #     })
            #     quote._onchange_amount_total()
            #     old_amount = 0.0

            # 5) Message post (sin HTML)
            msg = _(
                "Reactivación de contrato:\n"
                "- Fecha de reactivación: %(today)s\n"
                "- Cuota del mes recalculada por días restantes: %(days_remaining)s/%(days_in_month)s\n"
                "- Tarifa mensual base: %(monthly_rate)s\n"
                "- Valor anterior cuota mes actual: %(old_amount)s\n"
                "- Nuevo valor cuota mes actual: %(new_amount)s\n"
                "- Meses en pausa marcados como cancelados: %(canceled_count)s"
            ) % {
                      'today': today.strftime('%d/%m/%Y'),
                      'days_remaining': days_remaining,
                      'days_in_month': days_in_month,
                      'monthly_rate': currency.format(monthly_rate),
                      'old_amount': currency.format(old_amount),
                      'new_amount': currency.format(new_amount),
                      'canceled_count': canceled_count,
                  }

            order.message_post(body=Markup(msg))

    def action_set_subscription_state_to_install(self):
        """9_to_install"""
        for order in self:
            order.subscription_state = '9_to_install'

    def action_set_subscription_state_to_reinstall(self):
        """10_to_reinstall"""
        for order in self:
            order.subscription_state = '10_to_reinstall'

    def action_set_subscription_state_removed(self):
        """11_removed"""
        for order in self:
            order.subscription_state = '11_removed'

    def action_set_subscription_state_rejected(self):
        """12_rejected"""
        for order in self:
            order.subscription_state = '12_rejected'

    def action_set_subscription_state_courtesy(self):
        """14_courtesy"""
        for order in self:
            order.subscription_state = '14_courtesy'

    def action_set_subscription_state_churn(self):
        """6_churn"""
        for order in self:
            order.subscription_state = '6_churn'

    def write(self, values):
        if 'subscription_state' in values:
            self.project_id.sudo().sale_line_id = False
        return super(SaleOrder, self).write(values)


    def _create_recurring_invoice(self, batch_size=30):
        pass

    def _create_invoices(self, grouped=False, final=False, date=None):
        """ Override to increment periods when needed """
        pass

    def _track_subtype(self, initial_values):
        self.ensure_one()
        return False

