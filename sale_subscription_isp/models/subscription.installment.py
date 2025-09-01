from odoo import models, fields


class SubscriptionInstallment(models.Model):
    _name = "subscription.installment"
    _description = "Cuota de suscripción (pendiente/pagada)"

    subscription_id = fields.Many2one('sale.order', string="Contrato", ondelete='cascade', required=True)
    partner_id = fields.Many2one('res.partner', string="Cliente", required=True)
    date_due = fields.Date(string="Fecha de vencimiento", required=True)
    amount_total = fields.Monetary(string="Monto total", currency_field='currency_id', required=True)
    amount_subsidy = fields.Monetary(string="Subsidio", currency_field='currency_id')
    currency_id = fields.Many2one('res.currency', string="Moneda", required=True,
                                  default=lambda self: self.env.company.currency_id)
    state = fields.Selection([('pending', 'Pendiente'), ('paid', 'Pagada'), ('cancelled', 'Cancelada')],
                             default='pending', required=True)
    invoice_id = fields.Many2one('account.move', string="Factura")
    payment_ref = fields.Char(string="Referencia de pago (banco)")
    external_reference = fields.Char(string="Referencia externa (opcional)")

    _sql_constraints = [
        ('unique_subscription_due', 'unique(subscription_id, date_due)',
         'Ya existe una cuota para ese contrato y fecha.')
    ]

    def mark_as_paid(self, bank_ref=None, invoice=None):
        """Marcar cuota como pagada, linkear factura y referencia"""
        for rec in self:
            rec.payment_ref = bank_ref or rec.payment_ref
            if invoice:
                rec.invoice_id = invoice.id
            rec.state = 'paid'
