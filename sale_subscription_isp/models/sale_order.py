# Copyright 2025 Manexware S.A.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from dateutil.relativedelta import relativedelta

from odoo import fields, models, api


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    quintil_flag = fields.Boolean(
        string='Tiene quintil?',
        required=False)
    quintil_id = fields.Many2one(
        comodel_name='cc.isp.quintil',
        string='Quintil',
        required=False)
    subsidy_months = fields.Integer(string="Meses de subsidio", default=36)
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
        selection=[('internet', 'Internet'),
                   ('duo', 'Internet + CATV'),
                   ('tv', 'CATV'), ],
        default='internet',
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

    def action_confirm(self):
        res = super().action_confirm()
        # Generar cuotas solo si no existen
        for sub in self:
            existing = self.env['subscription.installment'].search([('subscription_id', '=', sub.id)], limit=1)
            if existing:
                continue
            today = fields.Date.today()
            # Crear 36 meses de cuotas por defecto (ajustable)
            months_to_create = 36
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
            for i in range(months_to_create):
                start = today.replace(day=1) + relativedelta(months=i + 1)
                end = start + relativedelta(day=31)
                due = end + relativedelta(months=1)
                #REALIZAR CAMBIOS PARA GENERAR NUMERO DE CUOTAS
                '''
                    100000 CUOTA DE SERVICIO
                    200001 CUOTAS NORMALES 36
                    30000N CUOTAS DE MORA -PENDIENTE-
                '''
                month_index = i + 1

                current_subsidy = quintil_amount if (sub.quintil_flag and month_index <= sub.subsidy_months) else 0.0
                vals = {
                    'name': f"{month_index:06d}",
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
                    # #instalacion solo si es primer mes
                    'amount_sop': sop_final,
                    # 'amount_plan_base': plan_base_amount,
                    'tax_iva': iva_amount,
                    'tax_911': tax_911_amount,
                    'tax_red_cross': tax_red_cross_amount,
                    'amount_total': total_amount
                    # if month_index == 1 else (total_amount - sop_final)
                }
                inst = self.env['subscription.installment'].create(vals)
                # inst.compute_totals()
                today = end + relativedelta(day=1)
        return res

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

    # def action_activate_service(self):
    #     for sub in self:
    #         if sub.subscription_state == 'progress' and not sub.activated and sub.invoice_status == 'upselling':
    #             # Suponemos que SmartOLT requiere ID de cliente y producto
    #             ConnectionSmartoltApi()
    #             self.env['res.company'].activate_onu(sub.partner_id, sub.recurring_invoice_line_ids.product_id)
    #             sub.activated = True
    #
    # def action_suspend_service(self):
    #     for sub in self:
    #         if sub.activated and sub.invoice_status == 'to_invoice':
    #             self.env['smartolt.api'].suspend_onu(sub.partner_id)
    #             sub.activated = False

    # def name_search(self, name='', args=None, operator='ilike', limit=100):
    #     args = args or []
    #     domain = []
    #     if name:
    #         domain = ['|', ('contract_number', operator, name), ('name', operator, name)]
    #     records = self.search(domain + args, limit=limit)
    #     return records.name_get()
