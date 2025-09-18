# Copyright 2025 Manexware S.A.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from dateutil.relativedelta import relativedelta
from pkg_resources import require

from odoo import fields, models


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
    price_internet = fields.Monetary(string='Precio Internet', currency_field='company_currency_id')
    price_tv = fields.Monetary(string='Precio TV', currency_field='company_currency_id')
    company_currency_id = fields.Many2one(
        comodel_name='res.currency', string="Moneda", required=True,
        default=lambda self: self.env.company.currency_id)
    contract_id = fields.Char(string="ID contrato")
    state = fields.Selection(
        selection_add=[
            ('cut', 'Cortado'),
            ('to_install', 'Por Instalar'),
            ('to_reinstall', 'Por Reinstalar'),
            ('removed', 'Retirado'),
            ('rejected', 'Rechazado'),
        ],
        ondelete={
            'cut': 'cascade',
            'to_install': 'cascade',
            'to_reinstall': 'cascade',
            'removed': 'cascade',
            'rejected': 'cascade',
        }
    )
    renewal_date = fields.Date(string="Fecha renovación")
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
        string='historial de Pago / cuotas',
        required=False)
    description = fields.Text(string="Descripción")
    contract_date = fields.Date(string="Fecha de Contrato")

    def action_confirm(self):
        res = super().action_confirm()
        # Generar cuotas solo si no existen
        for sub in self:
            existing = self.env['subscription.installment'].search([('subscription_id', '=', sub.id)], limit=1)
            if existing:
                continue
            start_date = fields.Date.today()
            # Crear 48 meses de cuotas por defecto (ajustable)
            months_to_create = 48
            for i in range(months_to_create):
                due_date = (start_date + relativedelta(months=+i))
                month_index = i + 1
                base_internet = float(sub.price_internet or 0.0)
                base_tv = float(sub.price_tv or 0.0)
                subsidy = 0.0
                if sub.quintil_flag and month_index <= sub.subsidy_months:
                    subsidy = self.quintil_id.amount
                vals = {
                    'subscription_id': sub.id,
                    'partner_id': sub.partner_id.id,
                    'date_due': due_date,
                    'month_index': month_index,
                    'amount_internet': base_internet,
                    'amount_tv': base_tv,
                    'amount_subsidy': subsidy,
                    'currency_id': sub.company_id.currency_id.id,
                }
                inst = self.env['subscription.installment'].create(vals)
                inst.compute_totals()
        return res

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

    def _record_display_name(self):
        """Controla cómo se muestran las órdenes en los Many2one"""
        result = {}
        for order in self:
            display = order.name
            if order.contract_id:
                display = f"{order.contract_id} - {order.name}"
            result[order.id] = display
        return result

    def name_search(self, name='', args=None, operator='ilike', limit=100):
        args = args or []
        domain = []
        if name:
            domain = ['|', ('contract_id', operator, name), ('name', operator, name)]
        records = self.search(domain + args, limit=limit)
        return [(rec.id, rec.display_name) for rec in records]