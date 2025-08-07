# Copyright 2025 Manexware S.A.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import models, fields, api
from odoo.exceptions import UserError

class CashboxCloseWizard(models.TransientModel):
    _name = 'cashbox.close.wizard'
    _description = 'Wizard de Cierre de Caja'

    session_id = fields.Many2one('cashbox.session', required=True)
    counted_balance = fields.Monetary('Saldo Contado', required=True)
    currency_id = fields.Many2one('res.currency', related='session_id.currency_id', store=True)

    def action_close(self):
        session = self.session_id
        if session.state != 'open':
            raise UserError("La sesión debe estar abierta.")
        session.end_balance = self.counted_balance
        session.state = 'closed'
        session.close_date = fields.Datetime.now()
        return {'type': 'ir.actions.act_window_close'}