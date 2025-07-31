from odoo import fields, models


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    payment_line_id = fields.Many2one('payment.line', string='Line of payment',
                                      required=False, readonly=False, ondelete="set null")
