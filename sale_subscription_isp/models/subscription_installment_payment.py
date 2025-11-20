# -*- coding: utf-8 -*-
from odoo import models, fields, api
from odoo.exceptions import UserError


class SubscriptionInstallmentPayment(models.Model):
    _name = "subscription.installment.payment"
    _description = "Pago Cuota de suscripción (pendiente/pagada)"

    name = fields.Char(string="Ref", required=True)
    date = fields.Date(string="Fecha", required=True)
    type = fields.Selection([('payment', 'Pago'), ('credit_note', 'Nota de Crédito')], string="Tipo", required=True)
    subscription_installment_id = fields.Many2one(
        comodel_name='subscription.installment', string="Cuota", ondelete='cascade', required=True)

    currency_id = fields.Many2one('res.currency', string="Moneda", required=True,
                                  default=lambda self: self.env.company.currency_id)

    invoice_id = fields.Many2one('account.move', string="Factura")
    payment_id = fields.Many2one('account.payment', string="Pago")
    amount = fields.Monetary(string="Cantidad", required=True)

