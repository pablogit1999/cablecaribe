from odoo import models, fields, api, Command
from odoo.exceptions import UserError


class SubscriptionPaymentWizard(models.TransientModel):
    _name = 'subscription.payment.wizard'
    _description = 'Wizard para pago de subscripción '

    wizard_id = fields.Many2one('subscription.installment.wizard', ondelete='cascade')
    journal_id = fields.Many2one('account.journal', string='Diario', required=True)
    ref = fields.Char(string='Referencia')
    bank_id = fields.Many2one('res.bank', string='Banco')
    credit_card_id = fields.Many2one('credit.card')
    lote = fields.Char(string='Lote')
    currency_id = fields.Many2one(
        'res.currency', string='Moneda', default=lambda self: self.env.company.currency_id)
    amount = fields.Monetary('Monto', required=True)
    payment_file = fields.Binary('Archivo de pago')

