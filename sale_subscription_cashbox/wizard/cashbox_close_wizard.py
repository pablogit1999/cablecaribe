from odoo import models, fields, api
from odoo.exceptions import UserError

class CashboxCloseWizard(models.TransientModel):
    _name = 'cashbox.close.wizard'
    _description = 'Wizard de Cierre de Caja'

    session_id = fields.Many2one('cashbox.session', string="Sesión de Caja", required=True)
    real_balance = fields.Monetary("Saldo Contado", required=True)
    currency_id = fields.Many2one('res.currency', related='session_id.currency_id', readonly=True)

    def action_confirm_close(self):
        if not self.session_id or self.session_id.state != 'open':
            raise UserError("La sesión debe estar abierta para poder cerrarla.")
        # Actualizar saldo final y cerrar sesión
        self.session_id.write({
            'start_balance': self.real_balance,
            'state': 'closed',
            'date_close': fields.Datetime.now()
        })
        return {'type': 'ir.actions.act_window_close'}
