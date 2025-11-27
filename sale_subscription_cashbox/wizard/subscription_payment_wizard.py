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
    amount = fields.Monetary('Monto')
    payment_file = fields.Binary('Archivo de pago')
    is_tc = fields.Boolean("Es TC", related='journal_id.is_tc')
    is_check = fields.Boolean("Es cheque", related='journal_id.is_check')
    is_bank_transfer = fields.Boolean("Es Transferencia bancaria", related='journal_id.is_bank_transfer')
    change = fields.Monetary('Cambio')


    @api.onchange('amount')
    def _onchange_amount(self):
        self.ensure_one()
        self.write({'amount': self.amount})
        self.wizard_id.compute_total_tx()

    @api.onchange('amount_received')
    def _onchange_amount_received(self):
        if self.type == 'cash':
            self.change =self.amount_received -  (self.wizard_id.total_selected - self.wizard_id.advance)
            self.amount = self.amount_received - self.change

    def action_save(self):
        self.ensure_one()
        self.write({'amount': self.amount})
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'subscription.installment.wizard',
            'view_mode': 'form',
            'res_id': self.wizard_id.id
        }

