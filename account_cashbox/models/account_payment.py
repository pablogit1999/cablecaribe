# Copyright 2025 Manexware S.A.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    cashbox_session_id = fields.Many2one(
        'account.cashbox.session',
        string='Session',
        readonly=True,
        store=True
    )

    @api.model
    def create(self, vals):
        payment = super().create(vals)

        # Vincular pago con la sesión abierta automáticamente
        user = self.env.user
        session = self.env['cashbox.session'].search([
            ('user_id', '=', user.id),
            ('state', '=', 'open'),
            ('cashbox_id.allowed_user_ids', 'in', user.id),
        ], limit=1)

        if session:
            payment.cashbox_session_id = session.id
        else:
            raise UserError(
                "No tienes ninguna sesión de caja abierta. Debes abrir una sesión antes de registrar pagos.")
        return payment