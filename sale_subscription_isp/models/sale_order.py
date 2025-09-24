# Copyright 2025 Manexware S.A.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
import json
import logging

from dateutil.relativedelta import relativedelta

from odoo import fields, models, api, _
from odoo.addons.smartolt_connector.models.connection import ConnectionSmartoltApi

_logger = logging.getLogger(__name__)


class SaleOrder(models.Model):
    _inherit = 'sale.order'
    _order = 'name desc'

    quintil_flag = fields.Boolean(
        string='Tiene quintil?',
        required=False)
    quintil_id = fields.Many2one(
        comodel_name='cc.isp.quintil',
        string='Quintil',
        related='partner_id.quintil_id',
        store=True)
    subsidy_months = fields.Integer(string="Meses de subsidio")

    @api.onchange('quintil_flag')
    def _onchange_activated(self):
        if self.quintil_flag:
            self.subsidy_months = self.partner_id.subsidy_months
        else:
            self.subsidy_months = 0

    activated = fields.Boolean(string="Servicio Activado", default=False)
    courtesy = fields.Boolean(string='Como cortesía')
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
    # renewal_date = fields.Date(string="Fecha renovación")
    plan_type = fields.Selection(
        string='Tipo plan',
        selection=[('simple', 'Internet'),
                   ('duo', 'Internet + CATV'),
                   ('tv', 'CATV'), ],
        default='simple',
        required=True, )
    sale_plan_id = fields.Many2one(
        comodel_name='cc.isp.plan',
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
    duration = fields.Integer(string="Duración", compute="_compute_meses_diferencia",
        store=True)
    penalidad = fields.Float(string="Penalidad")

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
        """
        Personalizar cómo se muestran las órdenes de venta en los campos Many2one
        """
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
        """
        Personalizar la búsqueda en campos Many2one
        """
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
    def action_confirm(self):
        res = super().action_confirm()
        # Generar cuotas solo si no existen
        for sub in self:
            existing = self.env['subscription.installment'].search([('subscription_id', '=', sub.id)], limit=1)
            if existing:
                continue

            # Calcular fecha de inicio considerando promoción "mes gratis"
            start_date = self._calculate_billing_start_date()

            # Crear 36 meses de cuotas por defecto (ajustable)
            months_to_create_with_quintil = 37
            months_to_create_not_quintil = 13
            plan = sub.sale_plan_id
            if not plan:
                continue

            # Datos base para cálculos
            quintil_amount = sub.quintil_id.amount if sub.quintil_flag else 0.0
            tax_911_product = self.env['product.product'].search([('default_code', '=', '99')], limit=1)
            tax_red_cross_product = self.env['product.product'].search([('default_code', '=', '02')], limit=1)
            # Obtener tasa de IVA
            main_product = self.env['product.product'].search([('name', '=', plan.name)], limit=1)
            tax_rate = main_product.taxes_id[:1].amount if main_product.taxes_id else 13.0
            tax_multiplier = 1 + (tax_rate / 100)

            # tipo de plan
            #aqui el error no dice duo ni tv solo internet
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
            #tv e internet calculo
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



            # soporte
            sop_final = sop_amount if not sub.courtesy else 0.0

            pre_calculated = plan_base_amount + sop_final

            # Calcular IVA sobre el plan base
            iva_amount = pre_calculated * (tax_rate / 100.0)

            # Calcular total final
            total_amount = plan_base_amount + iva_amount + tax_911_amount + tax_red_cross_amount + sop_final

            # Obtener producto de instalación (PASUB)
            pasub_product = self.env['product.product'].search([('default_code', '=', 'PASUB')], limit=1)
            tax_rate_pasub = pasub_product.taxes_id[:1].amount if pasub_product.taxes_id else 13.0
            pasub_price = pasub_product.list_price if pasub_product else 0.0
            pasub_price_tax = pasub_price * (tax_rate_pasub / 100.0)
            pasub_price_total = pasub_price + pasub_price_tax

            # Crear cuotas
            current_date = start_date
            if quintil_amount > 0:
                for i in range(months_to_create_with_quintil):
                    # Calcular fechas secuenciales correctamente
                    start = current_date.replace(day=1)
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
                        # Primera cuota - INSTALACIÓN (PASUB)
                        if sub.courtesy:
                            final_total = 0.0  # Si es cortesía, la instalación es gratis
                            pasub_final = 0.0
                            tax_final = 0.0
                        else:
                            final_total = pasub_price_total
                            pasub_final = pasub_price
                            tax_final = pasub_price_tax

                        # Para cuota de instalación, no aplicar descuentos promocionales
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
                            'amount_total': final_total
                        }
                    else:
                        # Cuotas de servicio mensual
                        # Calcular total base del servicio (con soporte incluido)
                        service_base = plan_base_amount + sop_final  # Soporte va a todas las cuotas de servicio
                        service_iva = service_base * (tax_rate / 100.0)
                        service_total = service_base + service_iva + tax_911_amount + tax_red_cross_amount

                        # Aplicar promoción si corresponde
                        final_total = self._apply_promotion_discount(service_total, month_index)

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
                            'amount_total': final_total
                        }

                    installment = self.env['subscription.installment'].create(vals)

                    # Si es cortesía, marcar primera cuota como pagada
                    if sub.courtesy and month_index == 1:
                        installment.state = 'paid'
                        installment.payment_date = fields.Date.today()

                    # Avanzar al siguiente mes
                    current_date = current_date + relativedelta(months=1)
            else:
                for i in range(months_to_create_not_quintil):
                    # Calcular fechas secuenciales correctamente
                    start = current_date.replace(day=1)
                    end = start + relativedelta(day=31)  # Último día del mes
                    due = end + relativedelta(months=1, day=1)  # Primer día del mes siguiente

                    month_index = i + 1
                    if month_index == 1:
                        installment_code = "100000"  # Cuota de instalación
                    else:
                        sequential_number = month_index - 1
                        installment_code = f"2{sequential_number:05d}"

                    current_subsidy = quintil_amount if (
                                sub.quintil_flag and month_index <= sub.subsidy_months) else 0.0

                    # Calcular valores según tipo de cuota
                    if month_index == 1:
                        # Primera cuota - INSTALACIÓN (PASUB)
                        if sub.courtesy:
                            final_total = 0.0
                            pasub_final = 0.0
                            tax_final = 0.0
                        else:
                            final_total = pasub_price_total
                            pasub_final = pasub_price
                            tax_final = pasub_price_tax

                        # Para cuota de instalación, no aplicar descuentos promocionales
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
                            'amount_total': final_total
                        }
                    else:
                        # Cuotas de servicio mensual
                        # Calcular total base del servicio (con soporte incluido)
                        service_base = plan_base_amount + sop_final  # Soporte va a todas las cuotas de servicio
                        service_iva = service_base * (tax_rate / 100.0)
                        service_total = service_base + service_iva + tax_911_amount + tax_red_cross_amount

                        # Aplicar promoción si corresponde
                        final_total = self._apply_promotion_discount(service_total, month_index)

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
                            'amount_total': final_total
                        }

                    installment = self.env['subscription.installment'].create(vals)

                    # Si es cortesía, marcar primera cuota como pagada
                    if sub.courtesy and month_index == 1:
                        installment.state = 'paid'
                        installment.payment_date = fields.Date.today()

                    # Avanzar al siguiente mes
                    current_date = current_date + relativedelta(months=1)



        return res

    def _calculate_billing_start_date(self):
        """Calcular fecha de inicio de facturación considerando mes gratis"""
        if not self.promotion_is_free_month:
            return fields.Date.today()

        today = fields.Date.today()
        end_of_month = today + relativedelta(day=31)
        days_to_month_end = (end_of_month - today).days

        # Si quedan más de 15 días del mes, facturar el próximo mes
        if days_to_month_end > 15:
            return today + relativedelta(months=1, day=1)
        else:
            # Si quedan 15 días o menos, facturar en dos meses
            return today + relativedelta(months=2, day=1)

    def _apply_promotion_discount(self, base_amount, month_index):
        """Aplicar descuento promocional según el mes"""
        if not self.promotion_id or month_index == 1:  # No aplicar a cuota de instalación (100000)
            return base_amount

        discount_percentage = 0.0
        promotion = self.promotion_id

        # Determinar hasta qué mes aplicar descuento
        max_month_to_apply = 1
        if self.promotion_month_to_apply == 'first_discount':
            max_month_to_apply = 2  # Solo segundo mes (primera cuota de servicio)
        elif self.promotion_month_to_apply == 'second_discount':
            max_month_to_apply = 3  # Hasta tercer mes
        elif self.promotion_month_to_apply == 'third_discount':
            max_month_to_apply = 4  # Hasta cuarto mes
        elif self.promotion_month_to_apply == 'fourth_discount':
            max_month_to_apply = 5  # Hasta quinto mes
        elif self.promotion_month_to_apply == 'fifth_discount':
            max_month_to_apply = 6  # Hasta sexto mes
        elif self.promotion_month_to_apply == 'sixth_discount':
            max_month_to_apply = 7  # Hasta séptimo mes

        # Aplicar descuento según el mes (ajustado para que month_index 2 = primera cuota de servicio)
        if month_index <= max_month_to_apply:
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

        if discount_percentage > 0:
            discount_amount = base_amount * (discount_percentage / 100.0)
            return base_amount - discount_amount

        return base_amount

    def _create_service_task(self, installment):
        """Crear tarea de servicio cuando es cortesía - DEPRECATED"""
        pass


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

    def action_activate_service(self, external_id):
        self.ensure_one()
        message = ''
        # Validar estado y cuota
        installment = self.installment_ids.search([
            ('subscription_id', '=', self.id),
            ('name', '=', '100000')
        ], limit=1)

        if self.subscription_state == '3_progress' and installment and installment.state == 'paid':
            company = self.company_id or self.env.company
            conn = ConnectionSmartoltApi(
                company.smartolt_url,
                company.get_smartolt_token()
            )
            try:
                json_data = conn.enable_onu(external_id)
                if json_data.get('status') and json_data.get('response_code') == 'success':
                    message += _('🟢 ONU habilitada correctamente.\n\n')
                    message += json.dumps(json_data['data']['response'], indent=2, ensure_ascii=False)
                    self.activated = True
                else:
                    message += _('⚠️ Error al habilitar ONU:\n\n')
                    message += json.dumps(json_data, indent=2, ensure_ascii=False)
            except Exception as e:
                _logger.exception("Error habilitando ONU para %s", self.display_name)
                message = _("Ocurrió un error al habilitar la ONU:\n%s") % str(e)
        else:
            message = _("La suscripción no está en progreso o la cuota inicial aún no está pagada.")

        self.display_message('Habilitar ONU', message)
        return message

    def action_suspend_service(self, external_id):
        self.ensure_one()
        message = ''

        if not self.activated:
            message = _("La suscripción ya está deshabilitada o no fue activada.")
        else:
            company = self.company_id or self.env.company
            conn = ConnectionSmartoltApi(
                company.smartolt_url,
                company.get_smartolt_token()
            )
            try:
                json_data = conn.disable_onu(external_id)
                if json_data.get('status') and json_data.get('response_code') == 'success':
                    message += _('🟢 ONU deshabilitada correctamente.\n\n')
                    message += json.dumps(json_data['data']['response'], indent=2, ensure_ascii=False)
                    self.activated = False
                else:
                    message += _('⚠️ Error al deshabilitar ONU:\n\n')
                    message += json.dumps(json_data, indent=2, ensure_ascii=False)
            except Exception as e:
                _logger.exception("Error deshabilitando ONU para %s", self.display_name)
                message = _("Ocurrió un error al deshabilitar la ONU:\n%s") % str(e)

        self.display_message(_('Deshabilitar ONU'), message)

        return {
            'type': 'ir.actions.act_window',
            'res_model': 'project.task',
            'view_mode': 'form',
            'views': [(self.env.ref('project.view_task_form2').id, 'form')],
            'res_id': self.id,
            'target': 'main',  # abre en el marco principal y limpia las migas
        }
