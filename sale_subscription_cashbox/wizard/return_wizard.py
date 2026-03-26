from odoo import models, fields, api
from odoo.exceptions import UserError


class ReturnWizard(models.TransientModel):
    _name = 'return.wizard'
    _description = 'Wizard de Cierre de Caja'

    subscription_installment_id = fields.Many2one('subscription.installment', string="Cuota", required=True)
    session_id = fields.Many2one('cashbox.session', string='Sesión', required=True)
    journal_id = fields.Many2one('account.journal', domain="[('use_in_cashbox', '=', True)]", string='Método de pago', required=True)

    @api.model
    def default_get(self, fields_list):
        result = super().default_get(fields_list)
        session_id = self.env['cashbox.session'].search([('user_id', '=', self.env.uid), ('state', '=', 'open')])
        if session_id:
            result['session_id'] = session_id.id
        else:
            raise UserError("Debe abrir una sesión de caja para hacer devolución")
        return result


    def action_confirm(self):
        for record in self:
            if record.subscription_installment_id.invoice_id:
                invoice = record.subscription_installment_id.invoice_id
                contract = record.subscription_installment_id.subscription_id

                # Make a credit note

                reference_document_id = self.env.ref('cr_electronic_invoice.ReferenceDocument_4')
                if invoice.tipo_documento == 'FE':
                    reference_document_id = self.env.ref(
                        'cr_electronic_invoice.ReferenceDocument_1')
                reference_code_id = self.env.ref('cr_electronic_invoice.ReferenceCode_1')
                credit_note_wizard = self.env['account.move.reversal'].with_context(
                    {'active_ids': [invoice.id], 'active_id': invoice.id,
                     'active_model': 'account.move'}).create({
                    'reason': '"Anulación de factura"',
                    'journal_id': invoice.journal_id.id,
                    'reference_document_id': reference_document_id.id,
                    'reference_code_id': reference_code_id.id,

                })
                credit_note_wizard._compute_from_moves()
                default_vals = {
                    **credit_note_wizard._prepare_default_reversal(invoice),
                    'session_id': record.session_id.id if record.session_id else False,
                    # aquí puedes inyectar campos extra
                }
                new_moves = invoice._reverse_moves(
                    default_values_list=[default_vals],
                )
                new_moves.action_post()

                journal_id = self.env['account.journal'].search([('code', '=', record.journal_id.code)], limit=1)
                if not journal_id:
                    raise UserError("No se encontró método de pago configurado para el código {}".format(record.journal_id.code))

                payment_method_line = journal_id.inbound_payment_method_line_ids[:1]
                if not payment_method_line:
                    raise UserError("No se ha configurado un método de pago de entrada para el diario de caja.")

                partner = invoice.partner_id
                contract_ref = contract.contract_number
                payment_lines_to_reconcile = self.env['account.move.line']

                payment_method_line = record.journal_id.inbound_payment_method_line_ids[:1]
                if not payment_method_line:
                    raise UserError("No se ha configurado un método de pago de entrada para el diario de caja.")


                payment = self.env['account.payment'].create({
                    'payment_type': 'outbound',
                    'partner_type': 'customer',
                    'partner_id': partner.id,
                    'amount': invoice.amount_total,
                    'currency_id': invoice.currency_id.id,
                    'journal_id': record.journal_id.id,
                    'payment_method_line_id': payment_method_line.id,
                    'cashbox_session_id': record.session_id.id if record.session_id else False ,
                    'contract': contract_ref,
                    'ref': f'Devolución cuotas contrato {contract_ref}',
                    'contract_id': contract.id,
                })
                payment.action_post()

                new_lines = payment.line_ids.filtered(
                    lambda l: l.account_id.account_type == 'asset_receivable' and not l.reconciled
                )
                payment_lines_to_reconcile += new_lines

                inv_lines = new_moves.line_ids.filtered(
                    lambda r: r.account_id.account_type == 'asset_receivable' and not r.reconciled
                )
                all_lines = payment_lines_to_reconcile + inv_lines
                if all_lines:
                    try:
                        all_lines.reconcile()
                    except Exception as e:
                        raise UserError(f"Error al conciliar pagos con la factura: {str(e)}")

                record.subscription_installment_id.message_post(body=f"Se realizo una devolución")
                record.subscription_installment_id.invoice_id = None
                return new_moves
