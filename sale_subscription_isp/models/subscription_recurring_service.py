from odoo import api, fields, models


class SubscriptionRecurringService(models.Model):
    _name = 'subscription.recurring.service'
    _description = 'Servicio adicional recurrente por contrato'
    _order = 'start_date desc, id desc'

    subscription_id = fields.Many2one(
        'sale.order',
        string='Contrato',
        required=True,
        ondelete='cascade',
    )
    product_id = fields.Many2one(
        'product.template',
        string='Servicio',
        required=True,
        domain=[('additional_service', '=', True), ('is_recurring_additional_service', '=', True)],
    )
    quantity = fields.Float(string='Cantidad', default=1.0, required=True)
    price_unit = fields.Monetary(string='Precio Unitario', required=True)
    start_date = fields.Date(string='Desde', required=True, default=fields.Date.context_today)
    end_date = fields.Date(string='Hasta')
    active = fields.Boolean(default=True)
    currency_id = fields.Many2one(
        'res.currency',
        string='Moneda',
        related='subscription_id.company_currency_id',
        store=True,
        readonly=True,
    )
    include_911_tax = fields.Boolean(
        string='Aplica 911',
        related='product_id.include_911_tax',
        readonly=True,
    )
    include_red_cross_tax = fields.Boolean(
        string='Aplica Cruz Roja',
        related='product_id.include_red_cross_tax',
        readonly=True,
    )
    amount_subtotal = fields.Monetary(
        string='Subtotal',
        compute='_compute_amount_subtotal',
        store=True,
    )

    @api.depends('quantity', 'price_unit')
    def _compute_amount_subtotal(self):
        for rec in self:
            rec.amount_subtotal = (rec.quantity or 0.0) * (rec.price_unit or 0.0)

    @api.onchange('product_id')
    def _onchange_product_id(self):
        for rec in self:
            if rec.product_id:
                rec.price_unit = rec.product_id.list_price
