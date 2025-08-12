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
    activated = fields.Boolean(string="Servicio Activado", default=False)
    courtesy = fields.Boolean(string='Como cortesía')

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


