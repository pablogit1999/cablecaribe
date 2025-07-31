from odoo import fields, models, api, _
from odoo.exceptions import UserError


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    custom_account_id = fields.Many2one('account.account', string='Account payment',
                                        help="This account will be used instead of the default "
                                             "one as the target account for the payment")

    account_payment_line_ids = fields.One2many('payment.line', 'payment_id', string='Lines of payment',
                                               copy=True,
                                               help="Use this field to add lines of payment to "
                                                    "the payment")

    @api.depends('journal_id', 'partner_id', 'partner_type', 'is_internal_transfer',
                 'destination_journal_id', 'custom_account_id')
    def _compute_destination_account_id(self):
        super(AccountPayment, self)._compute_destination_account_id()
        for record in self:
            if record.custom_account_id:
                record.destination_account_id = record.custom_account_id

    def _seek_for_lines(self):
        self.ensure_one()
        liquidity_lines, counterpart_lines, writeoff_lines = super(AccountPayment, self)._seek_for_lines()
        writeoff_lines = self.env['account.move.line']
        for line in self.move_id.line_ids:
            if line.account_id == self.custom_account_id and counterpart_lines.account_id != self.custom_account_id:
                counterpart_lines += line
        return liquidity_lines, counterpart_lines, writeoff_lines


    def _prepare_move_line_default_vals(self, write_off_line_vals=None, force_balance=None):
        ''' Prepare the dictionary to create the default account.move.lines for the current payment.
        :param write_off_line_vals: Optional list of dictionaries to create a write-off account.move.line easily containing:
            * amount:       The amount to be added to the counterpart amount.
            * name:         The label to set on the line.
            * account_id:   The account on which create the write-off.
        :param force_balance: Optional balance.
        :return: A list of python dictionary to be passed to the account.move.line's 'create' method.
        '''
        self.ensure_one()
        write_off_line_vals = write_off_line_vals or {}

        if not self.outstanding_account_id:
            raise UserError(_(
                "You can't create a new payment without an outstanding payments/receipts account set either on "
                "the company or the %s payment method in the %s journal.",
                self.payment_method_line_id.name, self.journal_id.display_name))

        # Compute amounts.
        write_off_line_vals_list = write_off_line_vals or []
        write_off_amount_currency = sum(x['amount_currency'] for x in write_off_line_vals_list)
        write_off_balance = sum(x['balance'] for x in write_off_line_vals_list)

        if self.payment_type == 'inbound':
            # Receive money.
            liquidity_amount_currency = self.amount
        elif self.payment_type == 'outbound':
            # Send money.
            liquidity_amount_currency = -self.amount
        else:
            liquidity_amount_currency = 0.0

        if not write_off_line_vals and force_balance is not None:
            sign = 1 if liquidity_amount_currency > 0 else -1
            liquidity_balance = sign * abs(force_balance)
        else:
            liquidity_balance = self.currency_id._convert(
                liquidity_amount_currency,
                self.company_id.currency_id,
                self.company_id,
                self.date,
            )
        counterpart_amount_currency = -liquidity_amount_currency - write_off_amount_currency
        counterpart_balance = -liquidity_balance - write_off_balance
        currency_id = self.currency_id.id

        # Compute a default label to set on the journal items.
        liquidity_line_name = ''.join(x[1] for x in self._get_liquidity_aml_display_name_list())
        counterpart_line_name = ''.join(x[1] for x in self._get_counterpart_aml_display_name_list())

        line_vals_list = [
            # Liquidity line.
            {
                'name': liquidity_line_name,
                'date_maturity': self.date,
                'amount_currency': liquidity_amount_currency,
                'currency_id': currency_id,
                'debit': liquidity_balance if liquidity_balance > 0.0 else 0.0,
                'credit': -liquidity_balance if liquidity_balance < 0.0 else 0.0,
                'partner_id': self.partner_id.id,
                'account_id': self.outstanding_account_id.id,
            },
            # # Receivable / Payable.
            # {
            #     'name': counterpart_line_name,
            #     'date_maturity': self.date,
            #     'amount_currency': counterpart_amount_currency,
            #     'currency_id': currency_id,
            #     'debit': counterpart_balance if counterpart_balance > 0.0 else 0.0,
            #     'credit': -counterpart_balance if counterpart_balance < 0.0 else 0.0,
            #     'partner_id': self.partner_id.id,
            #     'account_id': self.destination_account_id.id,
            # },
        ]
        line_sum_total = 0
        if self.account_payment_line_ids:
            line_sum_total = round(sum([line.amount for line in self.account_payment_line_ids]), 2)
            for line in self.account_payment_line_ids:
                if self.payment_type == 'inbound':
                    # Receive money.
                    line_amount_currency = -line.amount
                elif self.payment_type == 'outbound':
                    # Send money.
                    line_amount_currency = line.amount
                else:
                    line_amount_currency = 0.0
                line_balance = self.currency_id._convert(
                    line_amount_currency,
                    self.company_id.currency_id,
                    self.company_id,
                    self.date,
                )
                vals_line = {
                    'account_id': line.account_id.id,
                    'partner_id': line.partner_id.id or False,
                    'currency_id': currency_id,
                    'amount_currency': line_amount_currency,
                    'debit': line_balance if line_balance > 0.0 else 0.0,
                    'credit': -line_balance if line_balance < 0.0 else 0.0,
                    'name': line.name,
                    'payment_line_id': line.id,
                }
                line_vals_list.append(vals_line)
        if line_sum_total != self.amount:
            if self.payment_type == 'inbound':
                # Receive money.
                line_sume_amount_currency = -line_sum_total
            elif self.payment_type == 'outbound':
                # Send money.
                line_sume_amount_currency = line_sum_total
            else:
                line_sume_amount_currency = 0.0
            line_sum_balance = self.currency_id._convert(
                line_sume_amount_currency,
                self.company_id.currency_id,
                self.company_id,
                self.date,
            )
            if counterpart_balance > 0.0:
                amount_currency = counterpart_amount_currency - line_sum_total
            else:
                amount_currency = counterpart_amount_currency + line_sum_total
            vals = {
                'name': counterpart_line_name,
                'date_maturity': self.date,
                'amount_currency': amount_currency,
                'currency_id': currency_id,
                'debit': counterpart_balance - line_sum_balance if counterpart_balance > 0.0 else 0.0,
                'credit': (-counterpart_balance) + line_sum_balance if counterpart_balance < 0.0 else 0.0,
                'partner_id': self.partner_id.id,
                'account_id': self.destination_account_id.id,
            }
            line_vals_list.append(vals)
        return line_vals_list + write_off_line_vals_list

    def _get_trigger_fields_to_synchronize(self):
        res = super()._get_trigger_fields_to_synchronize()
        return res + ('account_payment_line_ids',)
    def _synchronize_to_moves(self, changed_fields):
        ''' Update the account.move regarding the modified account.payment.
        :param changed_fields: A list containing all modified fields on account.payment.
        '''
        if self._context.get('skip_account_move_synchronization'):
            return

        if not any(field_name in changed_fields for field_name in self._get_trigger_fields_to_synchronize()):
            return

        for pay in self.with_context(skip_account_move_synchronization=True):
            liquidity_lines, counterpart_lines, writeoff_lines = pay._seek_for_lines()

            # Make sure to preserve the write-off amount.
            # This allows to create a new payment with custom 'line_ids'.

            write_off_line_vals = []
            if liquidity_lines and counterpart_lines and writeoff_lines:
                write_off_line_vals.append({
                    'name': writeoff_lines[0].name,
                    'account_id': writeoff_lines[0].account_id.id,
                    'partner_id': writeoff_lines[0].partner_id.id,
                    'currency_id': writeoff_lines[0].currency_id.id,
                    'amount_currency': sum(writeoff_lines.mapped('amount_currency')),
                    'balance': sum(writeoff_lines.mapped('balance')),
                })

            line_vals_list = pay._prepare_move_line_default_vals(write_off_line_vals=write_off_line_vals)

            # line_ids_commands = [
            #     Command.update(liquidity_lines.id, line_vals_list[0]) if liquidity_lines else Command.create(line_vals_list[0]),
            #     Command.update(counterpart_lines.id, line_vals_list[1]) if counterpart_lines else Command.create(line_vals_list[1])
            # ]

            # for line in writeoff_lines:
            #     line_ids_commands.append((2, line.id))
            #
            # for extra_line_vals in line_vals_list[2:]:
            #     line_ids_commands.append((0, 0, extra_line_vals))

            line_ids_commands = [(6, 0, [])]
            for extra_line_vals in line_vals_list:
                line_ids_commands.append((0, 0, extra_line_vals))

            # Update the existing journal items.
            # If dealing with multiple write-off lines, they are dropped and a new one is generated.

            # pay.move_id.line_ids.unlink()
            pay.move_id\
                .with_context(skip_invoice_sync=True)\
                .write({
                    'partner_id': pay.partner_id.id,
                    'currency_id': pay.currency_id.id,
                    'partner_bank_id': pay.partner_bank_id.id,
                    'line_ids': line_ids_commands,
                })

    def _synchronize_from_moves(self, changed_fields):
        ''' Update the account.payment regarding its related account.move.
        Also, check both models are still consistent.
        :param changed_fields: A set containing all modified fields on account.move.
        '''
        if self._context.get('skip_account_move_synchronization'):
            return

        for pay in self.with_context(skip_account_move_synchronization=True):

            # After the migration to 14.0, the journal entry could be shared between the account.payment and the
            # account.bank.statement.line. In that case, the synchronization will only be made with the statement line.
            if pay.move_id.statement_line_id:
                continue

            move = pay.move_id
            move_vals_to_write = {}
            payment_vals_to_write = {}

            if 'journal_id' in changed_fields:
                if pay.journal_id.type not in ('bank', 'cash'):
                    raise UserError(_("A payment must always belongs to a bank or cash journal."))

            if 'line_ids' in changed_fields:
                all_lines = move.line_ids
                liquidity_lines, counterpart_lines, writeoff_lines = pay._seek_for_lines()

                # if len(liquidity_lines) != 1:
                #     raise UserError(_(
                #         "Journal Entry %s is not valid. In order to proceed, the journal items must "
                #         "include one and only one outstanding payments/receipts account.",
                #         move.display_name,
                #     ))

                # if len(counterpart_lines) != 1:
                #     raise UserError(_(
                #         "Journal Entry %s is not valid. In order to proceed, the journal items must "
                #         "include one and only one receivable/payable account (with an exception of "
                #         "internal transfers).",
                #         move.display_name,
                #     ))

                if any(line.currency_id != all_lines[0].currency_id for line in all_lines):
                    raise UserError(_(
                        "Journal Entry %s is not valid. In order to proceed, the journal items must "
                        "share the same currency.",
                        move.display_name,
                    ))

                # if any(line.partner_id != all_lines[0].partner_id for line in all_lines):
                #     raise UserError(_(
                #         "Journal Entry %s is not valid. In order to proceed, the journal items must "
                #         "share the same partner.",
                #         move.display_name,
                #     ))

                if counterpart_lines.account_id.account_type == 'asset_receivable':
                    partner_type = 'customer'
                else:
                    partner_type = 'supplier'

                liquidity_amount = liquidity_lines.amount_currency

                move_vals_to_write.update({
                    'currency_id': liquidity_lines.currency_id.id,
                    'partner_id': liquidity_lines.partner_id.id,
                })
                payment_vals_to_write.update({
                    'amount': abs(liquidity_amount),
                    'partner_type': partner_type,
                    'currency_id': liquidity_lines.currency_id.id,
                    'destination_account_id': counterpart_lines.account_id.id,
                    'partner_id': liquidity_lines.partner_id.id,
                })
                if liquidity_amount > 0.0:
                    payment_vals_to_write.update({'payment_type': 'inbound'})
                elif liquidity_amount < 0.0:
                    payment_vals_to_write.update({'payment_type': 'outbound'})

            move.write(move._cleanup_write_orm_values(move, move_vals_to_write))
            pay.write(move._cleanup_write_orm_values(pay, payment_vals_to_write))

    def action_post(self):
        values = super(AccountPayment, self).action_post()
        for record in self:
            for line in record.move_id.line_ids:
                if line.payment_line_id and line.payment_line_id.account_id.reconcile:
                    (line.payment_line_id.aml_id + line).reconcile()
        return values

    def action_cancel(self):
        for line in self.account_payment_line_ids:
            if line.aml_id:
                line.aml_id.remove_move_reconcile()
        return super(AccountPayment, self).action_cancel()


class PaymentLine(models.Model):
    _name = 'payment.line'
    _description = 'Detalle de Pago'

    payment_id = fields.Many2one('account.payment', string='Payment',
                                 required=True, readonly=False, ondelete="cascade")
    name = fields.Char(string='Description', index=True,
                       required=True, readonly=False, default="/")
    currency_id = fields.Many2one('res.currency', string='Currency', related='payment_id.currency_id')
    account_id = fields.Many2one('account.account', string='Account', required=True, readonly=False,
                                 ondelete="restrict")
    amount = fields.Monetary('Amount', digits=(16, 2), readonly=False, required=True)
    partner_id = fields.Many2one('res.partner', string='Partner',
                                 required=False, readonly=False, ondelete="restrict")
    move_id = fields.Many2one('account.move', string='Account Move',
                              required=False, readonly=False, ondelete="set null")
    aml_id = fields.Many2one('account.move.line', string='Move line to reconcile',
                             domain="[('full_reconcile_id', '=', False), ('account_id', '=', account_id),"
                                    "('partner_id', '=', partner_id),('move_id.state', '=', 'posted')]",
                             required=False, readonly=False, ondelete="set null")
    move_ids = fields.One2many('account.move.line', 'payment_line_id', string='Moves created',
                               required=False, readonly=False)
    account_analytic_id = fields.Many2one('account.analytic.account',
                                          string='Analytic Account', ondelete="restrict")
