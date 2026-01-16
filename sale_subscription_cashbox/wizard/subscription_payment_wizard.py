from odoo import models, fields, api, Command
from odoo.exceptions import UserError


class SubscriptionPaymentWizard(models.TransientModel):
    _name = 'subscription.payment.wizard'
    _description = 'Wizard para pago de subscripción '
    _order = 'sequence'

    sequence = fields.Integer('Secuencia')
    wizard_id = fields.Many2one('subscription.installment.wizard', ondelete='cascade')
    journal_id = fields.Many2one('account.journal', string='Diario', required=True)
    type = fields.Selection(string='Tipo de pago', related='journal_id.type', readonly=True)
    ref = fields.Char(string='Referencia')
    bank_id = fields.Many2one('res.bank', string='Banco')
    credit_card_id = fields.Many2one('credit.card')
    lote = fields.Char(string='Lote')
    currency_id = fields.Many2one(
        'res.currency', string='Moneda', default=lambda self: self.env.company.currency_id)
    amount_received = fields.Monetary('Monto Recibido')
    date = fields.Date('Fecha', default=fields.Date.context_today)
    amount = fields.Monetary('Monto')
    payment_file = fields.Binary('Archivo de pago')
    bank_reference = fields.Char(string="Referencia Bancaria", copy=False)
    is_tc = fields.Boolean("Es TC", related='journal_id.is_tc')
    is_check = fields.Boolean("Es cheque", related='journal_id.is_check')
    is_bank_transfer = fields.Boolean("Es Transferencia bancaria", related='journal_id.is_bank_transfer')


    @api.onchange('amount')
    def _onchange_amount(self):
        self.ensure_one()
        self.write({'amount': self.amount})
        self.wizard_id.compute_total_tx()


    def action_save(self):
        self.ensure_one()
        self.write({'amount': self.amount,'amount_received': self.amount_received})
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'subscription.installment.wizard',
            'view_mode': 'form',
            'res_id': self.wizard_id.id
        }

