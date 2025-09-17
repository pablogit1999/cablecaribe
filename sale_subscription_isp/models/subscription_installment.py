from odoo import models, fields


class SubscriptionInstallment(models.Model):
    _name = "subscription.installment"
    _description = "Cuota de suscripción (pendiente/pagada)"

    subscription_id = fields.Many2one('sale.order', string="Contrato", ondelete='cascade', required=True)
    partner_id = fields.Many2one('res.partner', string="Cliente", required=True)
    date_due = fields.Date(string="Fecha de vencimiento", required=True)
    month_index = fields.Integer(string="Mes #", help="Mes ordinal desde inicio del contrato")
    amount_internet = fields.Monetary(string="Base Internet", currency_field='currency_id')
    amount_tv = fields.Monetary(string="Base TV", currency_field='currency_id')
    amount_subsidy = fields.Monetary(string="Subsidio estatal", currency_field='currency_id')
    tax_iva = fields.Monetary(string="IVA 13%", currency_field='currency_id')
    tax_911 = fields.Monetary(string="Impuesto 911", currency_field='currency_id')
    tax_cr = fields.Monetary(string="Cruz Roja", currency_field='currency_id')
    amount_total = fields.Monetary(string="Total cliente", currency_field='currency_id')
    currency_id = fields.Many2one('res.currency', string="Moneda", required=True,
                                  default=lambda self: self.env.company.currency_id)
    state = fields.Selection([('pending', 'Pendiente'), ('paid', 'Pagada'), ('cancelled', 'Cancelada')],
                             default='pending', required=True)
    invoice_id = fields.Many2one('account.move', string="Factura")
    payment_ref = fields.Char(string="Referencia de pago (banco)")
    external_reference = fields.Char(string="Referencia externa (opcional)")
    payment_date = fields.Date(string="Fecha de pago")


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

    def compute_totals(self):
        """Calcula impuestos y total según las bases guardadas en la cuota.
        - IVA 13% sobre internet + tv
        - Impuestos 911 y Cruz Roja solo sobre Internet
        - El subsidio resta del total a cobrar al cliente
        """
        for rec in self:
            iva_base = (rec.amount_internet or 0.0) + (rec.amount_tv or 0.0)
            rec.tax_iva = round(iva_base * 0.13, 2)
            rec.tax_911 = round((rec.amount_internet or 0.0) * 0.01, 2)  # EJ: 1% -> ajustar
            rec.tax_cr = round((rec.amount_internet or 0.0) * 0.005, 2)  # EJ: 0.5% -> ajustar
            gross = (rec.amount_internet or 0.0) + (rec.amount_tv or 0.0) + rec.tax_iva + rec.tax_911 + rec.tax_cr
            rec.amount_total = gross - (rec.amount_subsidy or 0.0)