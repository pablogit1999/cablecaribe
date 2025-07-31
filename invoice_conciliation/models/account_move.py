from odoo import fields, models, api
from odoo.exceptions import UserError


class AccountMove(models.Model):
    _inherit = 'account.move'

    conciliation_move_id = fields.Many2one('account.move', string="Factura de Cruce")
    account_move_ids = fields.One2many('account.move', 'conciliation_move_id', string="Asientos de cruce")

    def open_view_move(self):
        return self.generate_action(False, context=None)

    def open_view_move_others(self):
        amount = 0
        for record in self:
            amount += record.amount_residual
            if record.state not in 'posted':
                raise UserError('Debe seleccionar las facturas en estado abierto')
        context = {
            'amount': amount,
            'ids': self.ids
        }
        return self.generate_action(True, context=context)

    def generate_action(self, flag, context=None):
        line = self.line_ids.filtered(
            lambda x: x.move_id.move_type in ['out_invoice', 'in_invoice', 'in_receipt', 'out_receipt']
                      and x.account_id.account_type in ['asset_receivable', 'liability_payable']).account_id
        action = self.env.ref('invoice_conciliation.invoice_account_wizard_form_view')
        if flag:
            result = {
                'default_type': line.account_type,
                'default_amount': context['amount'],
                'default_invoice_ids': context['ids'],
                'default_flag': flag
            }
        else:
            result = {
                'default_account_id': line.id,
                'default_type': line.account_type,
                'default_amount': self.amount_residual,
                'default_partner_id': self.partner_id.id,
                'default_invoice_ids': [self.id],
                'default_flag': flag,
            }

        vals = {
            'type': 'ir.actions.act_window',
            'res_model': 'invoice.conciliation.wizard',
            'view_type': 'form',
            'view_mode': 'form',
            'views': [(action.id, 'form')],
            'view_id': action.id,
            'context': result,
            'target': 'new',
        }
        return vals
