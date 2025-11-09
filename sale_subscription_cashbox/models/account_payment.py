from odoo import models, fields


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    cashbox_session_id = fields.Many2one('cashbox.session', string="Sesión de Caja")
    contract = fields.Char(string="Contrato")
    contract_id = fields.Many2one(string="Contratos", comodel_name='sale.order')
    installment_ids = fields.Many2many('subscription.installment',
        string='Historial de Pago / cuotas',
        required=False)
