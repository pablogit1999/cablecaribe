# Copyright 2025 Manexware S.A.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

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

    def action_confirm(self):
        res = super().action_confirm()
        # Ajusta lógica: aquí generamos X meses desde la fecha de inicio del contrato
        for sub in self.filtered(lambda s: s.state == 'open' or s.state == 'progress'):
            # evita duplicados
            existing = self.env['subscription.installment'].search([('subscription_id', '=', sub.id)])
            if existing:
                continue
            start_date = sub.date_start or fields.Date.today()
            months_to_create = 12  # o calcula según Necesidad (12 meses contrato + prórrogas)
            for i in range(months_to_create):
                due_date = (start_date + relativedelta(months=+i))
                # Personaliza cálculo real: sumatoria de productos + subsidio
                subsidy_amount = 0.0
                # Aquí asumimos que sub.recurring_total existe (ajusta según tu modelo)
                try:
                    monthly_amount = float(sub.recurring_total or 0.0)
                except Exception:
                    monthly_amount = 0.0
                # aplicar subsidio hasta subsidy_months
                if i < sub.subsidy_months and sub.quintil_flag:
                    subsidy_amount = self.quintil_id.amount
                amount_total = monthly_amount - subsidy_amount
                self.env['subscription.installment'].create({
                    'subscription_id': sub.id,
                    'partner_id': sub.partner_id.id,
                    'date_due': due_date,
                    'amount_total': amount_total,
                    'amount_subsidy': subsidy_amount,
                    'currency_id': sub.pricelist_id.currency_id.id if sub.pricelist_id else sub.company_id.currency_id.id,
                })
        return res

    def action_activate_service(self):
        for sub in self:
            if sub.subscription_state == 'progress' and not sub.activated and sub.invoice_status == 'upselling':
                # Suponemos que SmartOLT requiere ID de cliente y producto
                self.env['smartolt.api'].activate_onu(sub.partner_id, sub.recurring_invoice_line_ids.product_id)
                sub.activated = True

    def action_suspend_service(self):
        for sub in self:
            if sub.activated and sub.invoice_status == 'to_invoice':
                self.env['smartolt.api'].suspend_onu(sub.partner_id)
                sub.activated = False


