
from datetime import datetime
import json

from odoo import models, fields, api, _
from odoo.exceptions import UserError


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    account_reconciliation_ids = fields.Many2many('account.reconciliation', 'account_move_line_rel', 'move_ids'
                                                  , 'journal_ids', string='Conciliaciones Bancarias'
                                                  , readonly=True, copy=False)
    has_reconciliation = fields.Boolean('Tiene Conciliación',
                                        compute='compute_has_reconciliation', store=True)

    is_bank_reconcile = fields.Boolean(string=u"¿Esta banco conciliado?", copy=False)

    payment_method_line_id = fields.Many2one('account.payment.method.line', string='Método de pago',
                                             related='payment_id.payment_method_line_id', store=True)
    bank_reference = fields.Char(string='Referencia Bancaria', copy=False)

    def action_make_confirm(self):
        self.ensure_one()
        if self.env.context.get('state') == 'close':
            raise UserError(_('No puedes conciliar una cuenta en estado Validado'))
        else:
            self.is_bank_reconcile = True
        return True

    def action_cancel_confirm(self):
        self.ensure_one()
        if self.env.context.get('state') == 'close':
            raise UserError(_('No puedes desconciliar una cuenta en estado Validado'))
        else:
            self.is_bank_reconcile = False
        return True

    @api.depends('account_reconciliation_ids')
    def compute_has_reconciliation(self):
        for record in self:
            record.has_reconciliation = bool(record.account_reconciliation_ids)

    def unlink(self):
        for record in self:
            if record.is_bank_reconcile:
                raise UserError("No puedes borrar una linea conciliada")
        return super(AccountMoveLine, self).unlink()