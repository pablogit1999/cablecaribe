# Copyright 2025 Manexware S.A.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
import logging

from dateutil.relativedelta import relativedelta

from odoo import fields, models, api
from odoo.addons.test_convert.tests.test_env import record

_logger = logging.getLogger(__name__)


class SaleOrder(models.Model):
    _inherit = 'sale.order'
    _order = 'name desc'

    quintil_flag = fields.Boolean(
        string='Tiene quintil?',
        required=False)
    quintil_id = fields.Many2one(
        comodel_name='cable.caribe.quintil',
        string='Quintil',
        store=True)
    subsidy_months = fields.Integer(string="Meses de subsidio")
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
    courtesy = fields.Boolean(string='Instalación de cortesía')
    courtesy_percentage = fields.Float(string='% descuento', default=0.00)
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
        default='simple',
        required=True, )
    sale_plan_id = fields.Many2one(
        comodel_name='smartolt.plan',
        string="Producto",
        domain=[('plan_type', '=', plan_type)],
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
    contract_date = fields.Date(string="Fecha de Contrato")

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
    promotion_id = fields.Many2one('subscription.promotion', string='Promoción Aplicada')
    promotion_month_to_apply = fields.Selection(
        selection=[
            ('first_discount', 'Primer mes'),
            ('second_discount', 'Segundo mes'),
            ('third_discount', 'Tercer mes'),
            ('fourth_discount', 'Cuarto mes'),
            ('fifth_discount', 'Quinto mes'),
            ('sixth_discount', 'Sexto mes')
        ],
        string="Mes de Promoción Aplicado"
    )
    promotion_is_free_month = fields.Boolean(string='Mes Gratis Aplicado')

    quote_due = fields.Integer(string='Quotas vencidas')
    balance_payment = fields.Float(string='Saldo a pagar')
    quote_due_flag = fields.Boolean(string='Tiene cuotas vencidas?', compute='_compute_quote_due_flag', store=True)
    days_cut = fields.Integer(string='Días para corte', default=24)

    @api.depends('quote_due')
    def _compute_quote_due_flag(self):
        for record in self:
            record.quote_due_flag = record.quote_due > 0

    @api.model
    def _get_display_name(self):
        return self.contract_number

    def name_get(self):
        """Personalizar cómo se muestran las órdenes de venta en los campos Many2one"""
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
        """Personalizar la búsqueda en campos Many2one"""
        if args is None:
            args = []

        domain = args.copy()

        if name:
            domain = ['|', '|',
                      ('name', operator, name),
                      ('contract_number', operator, name),
                      ('partner_id.name', operator, name)
                      ] + domain

        records = self.search(domain, limit=limit)
        return records.name_get()


    def action_create_order_line(self):
        self.order_line.unlink()
        self.order_line = self._create_order_line()
        self.alert_flag = False
        self.action_confirm()

    def _create_order_line(self):
        # tipo = self.env.context.get('tipo')  # se obtiene desde el botón
        # if not tipo:
        #     return
        # if tipo == 'DELETE':
        #     quintil_id = None
        #     self.quintil_id = None
        #     self.quintil_flag = False
        # else:
        #     quintil_id = self.env['cable.caribe.quintil'].search([('name','=', tipo)], limit=1)
        #     self.quintil_id = quintil_id.id
        quintil = quintil_id.amount if quintil_id else 0.00

        plan_type_selected = self.plan_type

        product_id = self.env['product.product'].search([('name', '=', self.sale_plan_id.name)], limit=1)
        tax_911 = self.env['product.product'].search([('default_code', '=', '99')], limit=1)
        tax_red_cross = self.env['product.product'].search([('default_code', '=', '02')], limit=1)
        if self.state != 'draft':
            self.sudo().write({'state': 'draft'})
        if product_id and tax_911 and tax_red_cross:
            order_lines = []
            tax_rate = product_id.taxes_id[:1].amount if product_id.taxes_id else 0
            tax = 1 + (tax_rate / 100)
            prices = self.sale_plan_id._calculate_price(self.quintil_flag, quintil)
            # 4. Cálculo del precio del producto principal
            # amount = self.sale_plan_id.amount
            # amount_duo = self.sale_plan_id.amount_duo
            #
            # internet_percent = self.sale_plan_id.internet_percent
            # sop_percent = self.sale_plan_id.sop_percent
            # internet_percent_duo = self.sale_plan_id.internet_percent_duo
            # sop_percent_duo = self.sale_plan_id.sop_percent_duo
            #
            # tax = 1 + (tax_rate / 100)
            # sop_amount = amount * (sop_percent / 100.0)
            # base_amount = amount - quintil - sop_amount
            # internet_amount = base_amount * (internet_percent / 100.0) / tax
            # tv_amount = base_amount * (self.sale_plan_id.tv_percent / 100.0) / tax
            # plan_amount = tv_amount + internet_amount
            # amount_911 = internet_amount * (tax_911.list_price if tax_911 else 0.0) / 100
            # amount_red_cross = internet_amount * (tax_red_cross.list_price if tax_red_cross else 0.0) / 100
            #
            # sop_amount_duo = amount_duo * (sop_percent_duo / 100.0)
            # base_amount_duo = amount_duo - quintil - sop_amount_duo
            # internet_amount_duo = base_amount_duo * (internet_percent_duo / 100.0) / tax
            # tv_amount_duo = base_amount_duo * (self.sale_plan_id.tv_percent_duo / 100.0) / tax
            # plan_amount_duo = tv_amount_duo + internet_amount_duo
            # amount_911_duo = internet_amount_duo * (tax_911.list_price if tax_911 else 0.0) / 100
            # amount_red_cross_duo = internet_amount_duo * (tax_red_cross.list_price if tax_red_cross else 0.0) / 100
            if self.sale_plan_id.only_tv:
                plan_type_selected = 'tv'
            if plan_type_selected == 'tv':
                final_price_unit = prices.plan_amount
            elif plan_type_selected == 'simple':
                final_price_unit = prices.plan_amount
            else:
                final_price_unit = prices.plan_amount_duo
            order_lines.append((0, 0, {
                'product_id': product_id.id,
                'product_uom_qty': 1,
                'price_unit': final_price_unit,
                'name': f"{product_id.name} - {plan_type_selected}",
            }))

            product_support = self.env['product.product'].search([('default_code', '=', 'SOPORTE')], limit=1)
            if product_support:
                if plan_type_selected == 'tv':
                    sop_price_unit = prices.sop_amount / tax
                elif plan_type_selected == 'simple':
                    sop_price_unit = prices.sop_amount / tax
                else:
                    sop_price_unit = prices.sop_amount_duo / tax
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
                            amount = prices.amount_911
                        else:
                            amount = prices.amount_911_duo
                    else:
                        if plan_type_selected == 'simple':
                            amount = prices.amount_red_cross
                        else:
                            amount = prices.amount_red_cross_duo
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

    def create_quotas(self):
        for sub in self:
            existing = self.env['subscription.installment'].search([('subscription_id', '=', sub.id)], limit=1)
            if existing:
                continue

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
            sop_final = sop_amount if not sub.courtesy else 0.0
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
                if month_index == 1:
                    # Cuota de instalación (PASUB)
                    if sub.courtesy:
                        final_total = pasub_price_total * (1 - (sub.courtesy_percentage / 100))
                        pasub_final = pasub_price * (1 - (sub.courtesy_percentage / 100))
                        tax_final = pasub_price_tax * (1 - (sub.courtesy_percentage / 100))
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
                        'currency_id': sub.company_id.currency_id.id,
                        'amount_internet': 0.0,
                        'amount_tv': 0.0,
                        'amount_subsidy': 0.0,
                        'amount_sop': pasub_final,
                        'tax_iva': tax_final,
                        'tax_911': 0.0,
                        'tax_red_cross': 0.0,
                        'amount_total': final_total,
                        'promotion_applied': False,  # Instalación no tiene promoción
                    }
                    if final_total == 0:
                        vals.update({
                            'state': 'paid',
                            'payment_date': fields.Date.today()
                        })
                else:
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
                        'amount_total': final_total,
                        'promotion_applied': has_promotion,
                    }

                    # Agregar campos adicionales si hay promoción
                    if has_promotion:
                        vals.update({
                            'promotion_discount_percent': promotion_result['discount_percent'],
                            'promotion_discount_amount': promotion_result['discount_amount'],
                            'amount_before_promotion': promotion_result['original_amount'],
                        })

                installment = self.env['subscription.installment'].create(vals)

    def _calculate_billing_start_date(self):
        """CORRECCIÓN 1: Calcular fecha de inicio con regla de >15 días corregida"""
        today = fields.Date.today()

        # Si hay mes gratis, aplicar lógica especial
        if self.promotion_is_free_month:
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
        """Aplicar descuento promocional automáticamente según el mes"""
        if not self.promotion_id or month_index == 1:  # No aplicar a cuota de instalación
            return {'final_amount': base_amount, 'has_promotion': False, 'discount_percent': 0.0}

        promotion = self.promotion_id
        discount_percentage = 0.0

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

        # Calcular descuento si aplica
        if discount_percentage > 0:
            _logger.info(
                f"Aplicando descuento automático - Mes {month_index}: {discount_percentage} (formato decimal) sobre {base_amount}")
            discount_amount = base_amount * discount_percentage
            final_amount = base_amount - discount_amount

            return {
                'final_amount': final_amount,
                'has_promotion': True,
                'discount_percent': discount_percentage * 100,  # Para mostrar como porcentaje en la UI
                'discount_amount': discount_amount,
                'original_amount': base_amount
            }

        return {'final_amount': base_amount, 'has_promotion': False, 'discount_percent': 0.0}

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
            record.subsidy_months = paid_service_installments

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
