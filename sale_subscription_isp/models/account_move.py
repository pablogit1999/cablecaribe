# -*- coding: utf-8 -*-

import logging
from odoo import models, fields, api, _

_logger = logging.getLogger(__name__)


class AccountMove(models.Model):
    _inherit = "account.move"

    decimal_move_id = fields.Many2one('account.move')
    contract_id = fields.Many2one('sale.order', string="Contrato")
    amount_cashbox_payment = fields.Monetary()
    change = fields.Monetary()

    def _post(self, soft=True):
        vals = super(AccountMove, self)._post(soft=soft)
        journal_dif = self.env['account.journal'].sudo().search([('code', '=', 'INVD')])
        if journal_dif:
            for record in vals:
                if record.move_type == 'out_invoice' and not record.decimal_move_id:
                    decimal = record.amount_total - int(record.amount_total)
                    line_dict = [(0, 0, {
                        'account_id': record.line_ids.filtered(
                            lambda x: x.move_id.move_type in ['out_invoice']
                                      and x.account_id.account_type in ['asset_receivable']).account_id.id,
                        'partner_id': record.partner_id.id,
                        'name': 'Cruce de decimales: ' + record.name,
                        'debit': 0,
                        'credit': decimal})]
                    val_line = {
                        'account_id': journal_dif.default_account_id.id,
                        'name': 'Cruce de decimales: ' + record.name,
                        'partner_id': record.partner_id.id,
                        'debit': decimal,
                        'credit': 0}
                    line_dict.append((0, 0, val_line))

                    vals_move = {
                        'journal_id': journal_dif.id,
                        'date': record.date,
                        'move_type': 'entry',
                        'line_ids': line_dict,
                    }
                    move_create = self.create(vals_move)
                    move_create.action_post()
                    record.decimal_move_id = move_create.id
                    invoice_lines = record.line_ids.filtered(
                        lambda l: l.move_id.move_type in ['out_invoice']
                                  and l.account_id.account_type in ['asset_receivable']
                                  and not l.reconciled)
                    if not invoice_lines:
                        continue
                    move_lines = move_create.line_ids.filtered(
                        lambda l: l.account_id == invoice_lines[0].account_id
                                  and not l.reconciled)
                    if move_lines:
                        (invoice_lines + move_lines).reconcile()
        return vals
