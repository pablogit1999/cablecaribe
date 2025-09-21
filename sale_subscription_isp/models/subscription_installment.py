from odoo import models, fields


class SubscriptionInstallment(models.Model):
    _name = "subscription.installment"
    _description = "Cuota de suscripción (pendiente/pagada)"

    name = fields.Char(string="No. Cuota", required=True)
    subscription_id = fields.Many2one(
        comodel_name='sale.order', string="Orden de subscripción", ondelete='cascade', required=True)
    contract_number = fields.Char(string="No. Contrato", required=True)
    partner_id = fields.Many2one('res.partner', string="Cliente", required=True)
    start = fields.Date(string="Desde", required=True)
    end = fields.Date(string="Hasta", required=True)
    due = fields.Date(string="Fecha de vencimiento", required=True)
    month_index = fields.Integer(string="Mes #", help="Mes ordinal desde inicio del contrato")
    amount_internet = fields.Monetary(string="Base Internet", currency_field='currency_id')
    amount_tv = fields.Monetary(string="Base TV", currency_field='currency_id')
    amount_subsidy = fields.Monetary(string="Subsidio estatal", currency_field='currency_id')
    tax_iva = fields.Monetary(string="IVA 13%", currency_field='currency_id')
    tax_911 = fields.Monetary(string="Impuesto 911", currency_field='currency_id')
    tax_red_cross = fields.Monetary(string="Cruz Roja", currency_field='currency_id')
    amount_total = fields.Monetary(string="Total cliente", currency_field='currency_id')
    currency_id = fields.Many2one('res.currency', string="Moneda", required=True,
                                  default=lambda self: self.env.company.currency_id)
    state = fields.Selection([('pending', 'Pendiente'), ('paid', 'Pagada'), ('cancelled', 'Cancelada')],
                             default='pending', required=True)
    invoice_id = fields.Many2one('account.move', string="Factura")
    payment_ref = fields.Char(string="Referencia de pago (banco)")
    external_reference = fields.Char(string="Referencia externa (opcional)")
    payment_date = fields.Date(string="Fecha de pago")
    amount_sop = fields.Monetary(string="Soporte", currency_field='currency_id')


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

    def create_invoice(self):
        pass

    #DEF PARA PREVIW INVOICE
    def get_invoice_preview(self):
        for record in self:
            if record.invoice_id:
                html_preview = record.invoice_id.preview_invoice()
                return html_preview