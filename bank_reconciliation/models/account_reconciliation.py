# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError
from datetime import date as Date
from datetime import timedelta
from datetime import datetime
import pytz

import binascii
import logging
import tempfile
from datetime import datetime

import xlrd

_logger = logging.getLogger(__name__)



TYPE_MOV = [('CHE', 'Cheque'),
            ('DEP', 'Depósito'),
            ('N/D', 'Nota de débito'),
            ('N/C', u'Nota de crédito')]

class AccountReconciliation(models.Model):
    _name = "account.reconciliation"
    _order = "date desc, id desc"
    _inherit = ['mail.thread']
    _description = "Conciliación de documentos"

    def last_day_of_month(date):
        if date.month == 12:
            return date.replace(day=31)
        return date.replace(month=date.month + 1, day=1) - timedelta(days=1)

    def _get_opening_balance(self, journal_id):
        last_bnk_stmt = self.search([('journal_id', '=', journal_id)], limit=1)
        if last_bnk_stmt:
            return last_bnk_stmt.end_balance
        return 0

    def _set_opening_balance(self, journal_id):
        self.start_balance = self._get_opening_balance(journal_id)

    name = fields.Char(string='Referencia', compute='_compute_name', store=True, tracking=True)
    state = fields.Selection([('draft', 'Borrador'), ('close', 'Cerrado')], string='Estado', default="draft",
                             tracking=True)
    journal_id = fields.Many2one('account.journal', string='Diario', tracking=True)
    account_account_id = fields.Many2one('account.account', store=True, related='journal_id.default_account_id',
                                         tracking=True)
    date = fields.Date('Fecha', required=True, index=True, copy=False,
                       default=fields.Date.context_today, tracking=True)

    start_date = fields.Date(string='Fecha inicial', required=True,
                             default=Date(Date.today().year, Date.today().month, 1), tracking=True)
    end_date = fields.Date(string='Fecha final', required=True,
                           default=last_day_of_month(Date(Date.today().year, Date.today().month, 1)),
                           tracking=True)
    journal_start = fields.Monetary('Libro inicial', compute="_compute_balance", store=True)
    journal_income = fields.Monetary('Ingresos Libros', compute="_compute_balance", store=True)
    journal_expenses = fields.Monetary('Egresos Libros', compute="_compute_balance", store=True)
    journal_end = fields.Monetary('Libro final', compute="_compute_balance", store=True)
    start_balance = fields.Monetary(string='Balance Inicial', required=True, tracking=True)
    income_balance = fields.Monetary(string='Ingresos', required=False)
    expenses_balance = fields.Monetary(string='Egresos')
    end_balance = fields.Monetary(string='Balance Final', required=False)
    difference_start = fields.Monetary('Diferencia inicial', compute="_compute_difference", store=True)
    difference_income = fields.Monetary('Diferencia de Ingresos', compute="_compute_difference", store=True)
    difference_expenses = fields.Monetary('Diferencia de Egresos', compute="_compute_difference", store=True)
    difference_end = fields.Monetary('Diferencia final', compute="_compute_difference", store=True)

    account_move_line_ids = fields.Many2many('account.move.line', 'account_move_line_rel', 'journal_ids', 'move_ids',
                                             domain="[('account_id','=',account_account_id),"
                                                    "('is_bank_reconcile','=',False),"
                                                    "('move_id.state', '=', 'posted'),"
                                                    "('date','<=',end_date)]", string="Entradas de diario")
    bank_statement = fields.Monetary(string='Saldo según extracto bancario')
    currency_id = fields.Many2one('res.currency', compute='_compute_currency', string="Moneda")
    company_id = fields.Many2one('res.company', u'Compañía', required=True, readonly=True,index=True,
                                  default=lambda self: self.env.company)

    auth_user = fields.Many2one('res.users', string='Autorizado por', tracking=True)
    # campo sin utilizar ↓
    type = fields.Selection([('bank', 'Banco'), ('cash', 'Efectivo'), ('tc', 'Tarjetas')])
    # pending_movements = fields.Boolean('Movimientos Pendientes', tracking=True)
    file_select = fields.Binary(string="Select Excel File")
    reconciliation_line_ids = fields.One2many('account.reconciliation.line', 'reconciliation_id',
                                              string='Referencia bancaria')
    note = fields.Char('Nota',
                       default='El excel debe contener las siguiente columnas: Fecha / Descripción / Referencia bancaria / Debe / Haber / Saldo')

    def remove_lines(self):
        if self.file_select:
            self.reconciliation_line_ids.unlink()

    def confirm_payment(self):
        self.ensure_one()

        lines = self.env['account.reconciliation.line'].search([
            ('reconciliation_id', '=', self.id),
            ('bank_reference', '!=', False),
            ('is_confirmed', '=', False),
        ])

        if not lines:
            return

        payments = self.env['account.payment'].search([
            ('bank_reference', 'in', lines.mapped('bank_reference')),
            ('state', '=', 'posted'),
        ])

        payment_refs = set(payments.mapped('bank_reference'))

        confirmed_lines = lines.filtered(
            lambda l: l.bank_reference in payment_refs
        )

        confirmed_lines.write({'is_confirmed': True})

        if confirmed_lines:
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': 'Conciliación bancaria',
                    'message': f'{len(confirmed_lines)} movimientos conciliados',
                    'type': 'success',
                    'sticky': False,
                }
            }

    def confirm_check(self):
        check_note_obj = self.env['check.note']
        process = False
        if self.reconciliation_line_ids:
            total_check = 0
            checks = []
            for reconciliation_line in self.reconciliation_line_ids:
                # CHEQUES
                if reconciliation_line.type_mov == 'CHE':
                    bank_reference = reconciliation_line.bank_reference
                    number = bank_reference.zfill(6)
                    check_note = check_note_obj.search([('number', 'ilike', number),
                                                        ('journal_id', '=', self.journal_id.id)])
                    if check_note:
                        aml_payable = check_note.payment_id.move_id.line_ids.filtered(
                            lambda r: not r.reconciled and r.account_id.internal_type in (
                                'liquidity') and r.type == 'check')
                        if aml_payable and not reconciliation_line.is_confirmed:
                            aml_payable.action_make_confirm()
                            reconciliation_line.is_confirmed = True
                            process = True
                            total_check += 1
                            checks.append(check_note.number)

            if process:
                msg = '{} Cheques conciliados'.format(total_check)
                self.env.user.notify_success(message=msg)
                self.message_post(body=("Cheques conciliados: {}".format(', '.join(checks))))

    def import_file(self):
        if self.file_select:
            try:
                fp = tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx")
                fp.write(binascii.a2b_base64(self.file_select))
                fp.seek(0)
                workbook = xlrd.open_workbook(fp.name)
                sheet = workbook.sheet_by_index(0)
            except Exception as error:
                raise ValidationError(_('No hay ningún archivo excel que procesar!'))

            return self.import_lines(sheet)

    def import_lines(self, sheet):
        reconciliation_model = self.env['account.reconciliation.line']

        for row_no in range(sheet.nrows):
            def check_string_type(input_string):
                try:
                    # Intenta convertir la cadena en un número decimal
                    float_value = float(input_string)
                    # Verifica si el valor es un número entero
                    if float_value.is_integer():
                        return 1
                    else:
                        return 2
                except ValueError:
                    # Si no se puede convertir a número, es alfanumérico
                    return 3

            if row_no > 0:
                line = list(
                    map(lambda row: isinstance(row.value, bytes) and row.value.encode('utf-8') or str(row.value),
                        sheet.row(row_no)))
                values = {}
                reference_type = check_string_type(line[3])
                if reference_type == 1:
                    reference = str(int(float(line[3])))
                else:
                    reference = str(line[3])
                if line[0]:
                    date = datetime.strptime(line[0], "%d/%m/%Y")
                else:
                    date = fields.Date.context_today(self)

                bank_reference_model = self.env['account.reconciliation.line'].search(
                    [('bank_reference', '=', reference)], limit=1)
                if bank_reference_model:
                    _logger.info('{} Duplicada'.format(bank_reference_model.bank_reference))
                else:
                    values.update({
                        'date': date,
                        'description': line[1],
                        'type_mov': line[2],
                        'bank_reference': reference,
                        'debit': line[4] or 0.0,
                        'credit': line[5] or 0.0,
                        'balance': line[6] or 0.0,
                        'reconciliation_id': self.id
                    })
                    reconciliation_model.create(values)

    @api.onchange('journal_id')
    def onchange_journal_id(self):
        self._set_opening_balance(self.journal_id.id)

    @api.depends('journal_id')
    def _compute_currency(self):
        self.currency_id = self.journal_id.currency_id or self.company_id.currency_id

    @api.onchange('account_move_line_ids')
    def onchange_account_move_line_ids(self):
        lines = []
        if self.state == 'draft':
            for account in self.account_move_line_ids:
                pass
                if account.is_bank_reconcile:
                    line = {
                        'date': account.date,
                        'name': account.name,
                        'partner_id': account.partner_id.id,
                        'ref': account.ref,
                        'debit': account.debit,
                        'credit': account.credit,
                        'amount': account.balance}
                    lines.append(line)
            #         if account.is_bank_reconcile:
            #             raise Warning("cuenta reconciliada")
            # self.line_ids = lines
            if lines:
                self.income_balance = sum([line['debit'] for line in lines])
                self.expenses_balance = sum([line['credit'] for line in lines])
                self.end_balance = sum([line['amount'] for line in lines]) + self.start_balance
                self.bank_statement = self.end_balance
            else:
                self.income_balance = sum([line['debit'] for line in lines])
                self.expenses_balance = sum([line['credit'] for line in lines])
                self.end_balance = sum([line['amount'] for line in lines]) + self.start_balance
                self.bank_statement = self.end_balance


    @api.depends('journal_id', 'start_date', 'end_date')
    def _compute_name(self):
        for record in self:
            if record.journal_id and record.start_date and record.end_date:
                record.name = "{} {} - {}".format(record.journal_id.name, record.start_date, record.end_date)

    @api.depends('start_date', 'end_date', 'account_account_id')
    def _compute_balance(self):
        for record in self:
            if record.state == "draft":
                account_lines_start = self.env['account.move.line'].search([('date', '<', record.start_date),
                                                                            ('account_id', '=',
                                                                             record.account_account_id.id),
                                                                            ('move_id.state', '=', 'posted'),
                                                                            ('company_id', '=', record.company_id.id)])
                account_lines_income = self.env['account.move.line'].search([('date', '>=', record.start_date),
                                                                             ('date', '<=', record.end_date),
                                                                             ('account_id', '=',
                                                                              record.account_account_id.id),
                                                                             ('move_id.state', '=', 'posted'),
                                                                             ('company_id', '=', record.company_id.id)])
                account_lines_expenses = self.env['account.move.line'].search([('date', '>=', record.start_date),
                                                                               ('date', '<=', record.end_date),
                                                                               ('account_id', '=',
                                                                                record.account_account_id.id),
                                                                               ('move_id.state', '=', 'posted'),
                                                                               ('company_id', '=',
                                                                                record.company_id.id)])
                account_lines_end = self.env['account.move.line'].search([('date', '<=', record.end_date),
                                                                          ('account_id', '=',
                                                                           record.account_account_id.id),
                                                                          ('move_id.state', '=', 'posted'),
                                                                          ('company_id', '=', record.company_id.id)])
                if account_lines_start:
                    record.journal_start = sum([line.balance for line in account_lines_start])
                if account_lines_income:
                    record.journal_income = sum([line.debit for line in account_lines_income])
                if account_lines_expenses:
                    record.journal_expenses = sum([line.credit for line in account_lines_expenses])
                if account_lines_end:
                    record.journal_end = sum([line.balance for line in account_lines_end])

    @api.depends('journal_start', 'journal_income', 'journal_expenses', 'journal_end',
                 'start_balance', 'income_balance', 'expenses_balance', 'end_balance')
    def _compute_difference(self):
        for record in self:
            if record.state == "draft":
                record.difference_start = record.journal_start - record.start_balance
                record.difference_income = record.journal_income - record.income_balance
                record.difference_expenses = record.journal_expenses - record.expenses_balance
                record.difference_end = record.journal_end - record.end_balance

    def button_dummy(self):
        self.onchange_account_move_line_ids()
        self._compute_balance()

    def action_delete_no_rencocilie(self):
        for record in self:
            for lines in record.account_move_line_ids:
                if not lines.is_bank_reconcile:
                    record.account_move_line_ids = [(3, lines.id, 0)]

    def action_delete_canceled(self):
        for record in self:
            for lines in record.account_move_line_ids.filtered(lambda x: x.move_id.state == 'cancel'):
                if not lines.is_bank_reconcile:
                    record.account_move_line_ids = [(3, lines.id, 0)]

    def action_confirm_all(self):
        for record in self:
            for line in record.account_move_line_ids:
                line.action_make_confirm()

    def action_cancel_all(self):
        for record in self:
            for line in record.account_move_line_ids:
                line.action_cancel_confirm()

    def action_open_lines(self):
        action = self.env.ref('account.action_account_moves_all').read()[0]
        view_tree_ref = self.env.ref('bank_reconciliation.account_move_line_reconciliation_tree_2_view').id
        view_form_ref = self.env.ref('account.view_move_line_form').id
        action['views'] = [(view_tree_ref, 'tree'), (view_form_ref, 'form')]
        action['domain'] = [('id', 'in', self.account_move_line_ids.ids)]
        return action

    def action_confirm(self):
        for record in self:
            record.action_delete_no_rencocilie()
            record.state = 'close'

    def action_draft(self):
        for record in self:
            record.state = 'draft'

    def unlink(self):
        for record in self:
            if record.state == 'close':
                raise ValidationError(_(u'No puedes borrar una conciliación en estado cerrado'))

            for line in record.account_move_line_ids:
                if line.is_bank_reconcile:
                    raise ValidationError(_('No puedes borrar una conciliación con movimientos conciliados'))
        return super(AccountReconciliation, self).unlink()

    def current_date(self):
        my_tz = pytz.timezone(self._context.get('tz') or 'UTC')
        return datetime.now(my_tz).strftime('%d/%m/%Y %H:%M:%S')

    def current_user(self):
        return self.env.user.name

    def get_total_value(self):
        return format(sum([record.balance for record in self]), ".2f")

    deposits_bank_ids = fields.Many2many('account.move.line', string="Depositos y Créditos no incluidos",
                                         relation='account_move_line_account_reconciliation_deposits_bank_rel_')
    debits_bank_ids = fields.Many2many('account.move.line', string="Débitos no registrados ",
                                       relation='account_move_line_account_reconciliation_debits_bank_rel_')
    checks_bank_ids = fields.Many2many('account.move.line', string="Cheques girados y no cobrados",
                                       relation='account_move_line_account_reconciliation_checks_bank_rel_')
    deposits_book_ids = fields.Many2many('account.move.line', string="Depositos y otros Créditos no incluidos",
                                         relation='account_move_line_account_reconciliation_deposits_book_rel_')
    debits_book_ids = fields.Many2many('account.move.line', string="Débitos no registrados",
                                       relation='account_move_line_account_reconciliation_debits_book_rel_')

    def values_move_undefined(self):
        assignment = self.undefined_move_line()
        # Depositos
        if self.deposits_bank_ids:
            self.deposits_bank_ids = [(5, 0)]
        for rel_deposits_bank in assignment['deposits_bank']:
            self.deposits_bank_ids += rel_deposits_bank
        if self.deposits_book_ids:
            self.deposits_book_ids = [(5, 0)]
        for rel_deposits_book in assignment['deposits_book']:
            self.deposits_book_ids += rel_deposits_book
        # Conciliados
        if self.debits_book_ids:
            self.debits_book_ids = [(5, 0)]
        for rel_debit_book in assignment['lines_debit_book']:
            self.debits_book_ids += rel_debit_book
        # No Conciliados
        if self.checks_bank_ids:
            self.checks_bank_ids = [(5, 0)]
        for rel_check_bank in assignment['no_lines_check_bank']:
            self.checks_bank_ids += rel_check_bank
        if self.debits_bank_ids:
            self.debits_bank_ids = [(5, 0)]
        for rel_debit_bank in assignment['no_lines_debit_bank']:
            self.debits_bank_ids += rel_debit_bank

    def undefined_move_line(self):
        debits_u = self.journal_id.unidentified_debits_id
        deposits_u = self.journal_id.unidentified_deposits_id

        Move = self.env['account.move.line']

        # Depositos
        deposits_bank = []
        deposits_book = []

        # Movimientos conciliados
        lines_debit_book = []

        # Movimientos no conciliados
        no_lines_check_bank = []
        no_lines_debit_bank = []

        date_domain = [('date', '<=', self.end_date)]

        # bank_domain = [
        #     ('is_bank_reconcile', '=', False), ('journal_id', '=', self.journal_id.id),
        #     ('company_id', '=', self.company_id.id), ('move_id.state', '=', 'posted'),
        #     ('account_id', '=', self.journal_id.default_account_id.id)]

        bank_domain = [
            ('is_bank_reconcile', '=', False),
            ('company_id', '=', self.company_id.id), ('move_id.state', '=', 'posted'),
            ('account_id', '=', self.journal_id.default_account_id.id)]
        bank_move_line_ids = Move.search(date_domain + bank_domain)

        for result in bank_move_line_ids:
            if result.balance > 0:
                deposits_bank.append(result)
            else:
                if result.payment_id:
                    if result.payment_id.check_id:
                        no_lines_check_bank.append(result)
                else:
                    no_lines_debit_bank.append(result)
        date_domain = [('date', '>=', self.start_date),
                       ('date', '<=', self.end_date)]

        # date_domain = [('date', '<=', self.end_date)]

        if debits_u:
            debits_u_domain = [('account_id', '=', debits_u.id)]
            debits_u_line_ids = Move.search(date_domain + debits_u_domain)
            for debit_u_line in debits_u_line_ids:
                lines_debit_book.append(debit_u_line)

        if deposits_u:
            deposits_u_domain = [('account_id', '=', deposits_u.id)]
            deposits_u_line_ids = Move.search(date_domain + deposits_u_domain)
            for deposits_u_line in deposits_u_line_ids:
                deposits_book.append(deposits_u_line)

        return {
            'deposits_bank': deposits_bank,
            'deposits_book': deposits_book,
            'lines_debit_book': lines_debit_book,
            'no_lines_debit_bank': no_lines_debit_bank,
            'no_lines_check_bank': no_lines_check_bank,
        }

    def get_data_move_undefined(self):
        date_actually = datetime.now().strftime("%d-%b-%Y %H:%M")
        data = {'deposits_bank': 0, 'debit_bank': 0, 'check_bank': 0, 'deposits_book': 0, 'debit_book': 0}
        total = {'total_bank_a': 0, 'total_bank_b': 0, 'total_book_a': 0, 'total_book_b': 0}
        for deposits_bank in self.deposits_bank_ids:
            data['deposits_bank'] += deposits_bank.balance
        for debit_bank in self.debits_bank_ids:
            data['debit_bank'] += debit_bank.balance
        for check_bank in self.checks_bank_ids:
            data['check_bank'] += check_bank.balance
        for deposits_book in self.deposits_book_ids:
            data['deposits_book'] += deposits_book.balance
        for debit_book in self.debits_book_ids:
            data['debit_book'] += debit_book.balance
        total['total_bank_a'] = abs(data['deposits_bank']) + self.end_balance
        total['total_bank_b'] = data['debit_bank'] + data['check_bank']
        total_bank = total['total_bank_a'] - abs(total['total_bank_b'])
        # Libros
        total['total_book_b'] = data['debit_book']
        total_book = self.journal_end - (abs(data['deposits_book']) + abs(total['total_book_b']))
        total['total_book_a'] = self.journal_end - abs(data['deposits_book'])

        return {
            'date_actually': date_actually,
            'data': data,
            'total': total,
            'total_bank': total_bank,
            'total_book': total_book,
        }

class AccountReconciliationLine(models.Model):
    _name = 'account.reconciliation.line'
    _rec_name = 'bank_reference'
    _description = 'reconciliation line'
    _inherit = ['mail.thread']

    reconciliation_id = fields.Many2one('account.reconciliation', 'Reconciliation')
    date = fields.Date(string='Fecha', required=True,
                       default=lambda self: self._context.get('date', fields.Date.context_today(self)), tracking=True)
    company_id = fields.Many2one('res.company', string='Compañía', readonly=True, copy=False,
                                 default=lambda self: self.env.user.company_id.id)
    currency_id = fields.Many2one(string="Currency", related='company_id.currency_id', readonly=True, store=True)
    description = fields.Char(string='Descripción', required=True, tracking=True)
    bank_reference = fields.Char('Referencia Bancaria', tracking=True)
    debit = fields.Monetary(default=0.0, string='Debe', currency_field='currency_id', tracking=True)
    credit = fields.Monetary(default=0.0, string='Haber', currency_field='currency_id', tracking=True)
    balance = fields.Monetary(default=0.0, string='Saldo', currency_field='currency_id', tracking=True)
    amount = fields.Float(string='Importe')
    state_reconciliation = fields.Selection(string='Estado reconciliación', related='reconciliation_id.state')
    is_confirmed = fields.Boolean(string=u"¿Está confirmado?", copy=False, tracking=True)
    payment_id = fields.Many2one('account.payment', 'Pago', tracking=True)
    type_mov = fields.Selection(TYPE_MOV, string=u'Tipo de Movimiento', tracking=True)
    employee_id = fields.Many2one(comodel_name='res.partner', string='Confirmado a',
                                  domain=[('active', '=', True), ('employee', '=', True)], tracking=True)
    confirmation_date = fields.Date(string='Fecha de confirmación', tracking=True)
    type_reconciliation = fields.Selection([('income', 'Ingreso'), ('expense', 'Egreso')], string='Categoría',
                                           track_visibility='onchange')
    expense_type_id = fields.Many2one('expense.type', string='Tipo de gasto', tracking=True)
    move_line_id = fields.Many2one(
        'account.move.line',
        string='Move Line',
        required=True,
        ondelete='cascade'
    )

    def unlink(self):
        for record in self:
            if record.is_confirmed or record.payment_id:
                raise UserError("No se puede borrar un referencia ya confirmada o con un pago asociado.")
        return super(AccountReconciliationLine, self).unlink()

    def name_get(self):
        res = []
        for rec in self:
            type_mov = dict(rec._fields['type_mov'].selection).get(rec.type_mov)
            name = str(type_mov) + ' - ' + str(rec.bank_reference)
            res.append((rec.id, name))
        return res

    def action_make_confirm(self):
        for record in self:
            if record.state_reconciliation == 'close':
                raise ValidationError(
                    _('No puedes confirmar una referencia bancaria que se encuentra en una conciliaciòn validada'))
            else:
                self.is_confirmed = True
            return True

    def action_cancel_confirm(self):
        for record in self:
            if record.state_reconciliation == 'close':
                raise ValidationError(
                    _('No puedes cancelar una referencia que se encuentra en una conciliaciòn validada'))
            else:
                record.is_confirmed = False
                if record.payment_id:
                    record.payment_id.bank_reference = False
                    record.payment_id = False
            return True
