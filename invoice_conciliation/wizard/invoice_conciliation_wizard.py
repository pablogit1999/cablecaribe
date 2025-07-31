from odoo import models, fields, api, _
from datetime import datetime
from odoo.exceptions import ValidationError
from odoo.tools import float_compare


class InvoiceConciliationWizard(models.TransientModel):
    _name = "invoice.conciliation.wizard"
    _description = "Asientos de Cruce"

    partner_id = fields.Many2one('res.partner', string="Empresa")
    invoice_ids = fields.Many2many('account.move', string='Facturas')
    journal_id = fields.Many2one('account.journal', string="Diario")
    total_invoice = fields.Integer(compute='compute_total_invoice')
    amount = fields.Float('Monto')
    conciliation_line_ids = fields.One2many('invoice.conciliation.line.wizard', 'conciliation_id',
                                            string="Apuntes Contables")
    flag = fields.Boolean('Otras Cuentas')
    account_id = fields.Many2one('account.account', string="Cuenta Contable")
    counterpart_partner_id = fields.Many2one('res.partner', string="Empresa Contraparte")
    description = fields.Char('Descripción', default='Asiento de Cruce CxC/CxP')
    analytic_account_id = fields.Many2one('account.analytic.account', string='Cuenta Analítica',
                                          groups="analytic.group_analytic_accounting")
    type = fields.Char('Tipo')
    date = fields.Date('Fecha', default=datetime.now().date())
    amount_total = fields.Float('Monto total a Cruzar', compute='compute_amount_total_conciliation')

    @api.depends('invoice_ids')
    def compute_total_invoice(self):
        self.total_invoice = len(self.invoice_ids)

    def move_line(self):
        condition = ''
        if self.type == 'liability_payable':
            condition = ('account_id.account_type', '=', 'asset_receivable')
        if self.type == 'asset_receivable':
            condition = ('account_id.account_type', '=', 'liability_payable')
        if condition:
            domain = [('partner_id', '=', self.partner_id.id),
                      ('full_reconcile_id', '=', False),
                      ('move_id.state', '=', 'posted'),
                      ('amount_residual', '!=', 0), condition]

            line_ids = self.env['account.move.line'].search(domain)

            if self.conciliation_line_ids:
                for data in self.conciliation_line_ids:
                    self.conciliation_line_ids = [(3, data.id)]
            for line in line_ids:
                line_dict = {
                    'conciliation_id': self.id,
                    'move_line_id': line.id,
                    'amount': abs(line.amount_residual),
                }
                self.conciliation_line_ids = [(0, 0, line_dict)]

            context = self.env.context.copy()

            return {
                'type': 'ir.actions.act_window',
                'res_model': 'invoice.conciliation.wizard',
                'view_mode': 'form',
                'view_type': 'form',
                'context': context,
                'res_id': self.id,
                'views': [(False, 'form')],
                'target': 'new',
            }

    def conciliate_move(self):
        move = self.env['account.move']

        condition = False
        line_dict = []
        analytic = False
        if self.env.user.has_group("analytic.group_analytic_accounting"):
            analytic = self.analytic_account_id.id if self.analytic_account_id else False

        # Genera la lista de diccionario de los apuntes a cruzar
        for line in (line for line in self.conciliation_line_ids if line.validate):
            if abs(line.total_amount) >= line.amount:
                condition = True
                debit, credit = 0, 0
                if self.type == 'asset_receivable':
                    debit = abs(line.amount)
                if self.type == 'liability_payable':
                    credit = abs(line.amount)
                line_dict.append((0, 0, {
                    'account_id': line.move_line_id.account_id.id,
                    'partner_id': self.partner_id.id,
                    'name': line.name,
                    'debit': debit,
                    'credit': credit}))

        if float_compare(abs(self.amount_total), self.amount, 5) == 0:
            capture_name = []
            for invoice in self.invoice_ids:
                capture_name.append(invoice.name)
            name = ",".join(capture_name)
            condition = True
            debit, credit = 0, 0
            if self.type == 'asset_receivable':
                credit = abs(self.amount)
            if self.type == 'liability_payable':
                debit = abs(self.amount)
            val_line = {'account_id': self.account_id.id,
                        'partner_id': self.partner_id.id,
                        'name': 'Cruce: ' + name,
                        'debit': debit,
                        'credit': credit}
            if analytic:
                val_line['analytic_account_id'] = analytic
            line_dict.append((0, 0, val_line))

        vals_move = {
            'journal_id': self.journal_id.id,
            'date': self.date,
            'ref': self.description,
            'line_ids': line_dict,
        }

        # Genera el asiento contable y enlaza los pagos
        if condition:
            move_create = move.create(vals_move)
            move_create.action_post()

            for data in move_create.line_ids:
                for invoice in self.invoice_ids:
                    invoice.account_move_ids = [(4, move_create.id)]
                    for move in invoice.line_ids:
                        if data.account_id == move.account_id and data.account_id.reconcile:
                            (data + move).reconcile()
                    for line in (line for line in self.conciliation_line_ids if line.validate):
                        if data.account_id == line.move_line_id.account_id:
                            if data.account_id.reconcile and \
                                    float_compare(abs(data.amount_residual), abs(line.amount), 2) == 0 \
                                    and not line.move_line_id.reconciled:
                                (data + line.move_line_id).reconcile()

    def generate_move(self):
        line_dict = []
        move = self.env['account.move']
        analytic_move = False
        if self.env.user.has_group("analytic.group_analytic_accounting"):
            analytic_move = self.analytic_account_id.id if self.analytic_account_id else False
        if len(self.invoice_ids) == 1:
            debit, credit = 0, 0
            if self.type == 'asset_receivable':
                credit = abs(self.amount)
            if self.type == 'liability_payable':
                debit = abs(self.amount)
            line_dict.append((0, 0, {
                'account_id': self.invoice_ids[0].line_ids.filtered(
                    lambda x: x.move_id.move_type in ['out_invoice', 'in_invoice', 'in_receipt', 'out_receipt']
                              and x.account_id.account_type in ['asset_receivable', 'liability_payable']).account_id.id,
                'partner_id': self.invoice_ids[0].partner_id.id,
                'debit': debit,
                'credit': credit}))
        else:
            for invoice in self.invoice_ids:
                debit, credit = 0, 0
                if self.type == 'asset_receivable':
                    credit = abs(invoice.amount_residual)
                if self.type == 'liability_payable':
                    debit = abs(invoice.amount_residual)
                line_dict.append((0, 0, {
                    'account_id': invoice.line_ids.filtered(
                        lambda x: x.move_id.move_type in ['out_invoice', 'in_invoice', 'in_receipt', 'out_receipt']
                                  and x.account_id.account_type in ['asset_receivable',
                                                                    'liability_payable']).account_id.id,
                    'partner_id': invoice.partner_id.id,
                    'name': 'Cruce: ' + invoice.name,
                    'debit': debit,
                    'credit': credit}))

        debit, credit = 0, 0
        if self.type == 'asset_receivable':
            debit = abs(self.amount)
        if self.type == 'liability_payable':
            credit = abs(self.amount)
        val_line = {
            'account_id': self.account_id.id,
            'name': self.description + ' - ' + str(self.date),
            'partner_id': self.counterpart_partner_id.id,
            'debit': debit,
            'credit': credit}
        if analytic_move:
            val_line['analytic_account_id'] = analytic_move
        line_dict.append((0, 0, val_line))

        vals_move = {
            'journal_id': self.journal_id.id,
            'date': self.date,
            'ref': self.description,
            'line_ids': line_dict,
        }
        move_create = move.create(vals_move)
        move_create.action_post()
        for invoice in self.invoice_ids:
            invoice.account_move_ids = [(4, move_create.id)]
            account = invoice.line_ids.filtered(
                lambda x: x.move_id.move_type in ['out_invoice', 'in_invoice', 'in_receipt',
                                                  'out_receipt'] and x.account_id.account_type in ['asset_receivable',
                                                                                                   'liability_payable'])
        for data in move_create.line_ids.filtered(lambda x: x.account_id == account.account_id and not x.reconciled):
            if data.partner_id:
                (data + account).reconcile()

    # Suma los valores marcados
    @api.depends('conciliation_line_ids')
    def compute_amount_total_conciliation(self):
        for record in self:
            total = 0.0
            for line in (line for line in self.conciliation_line_ids if line.validate):
                total += line.amount
            record.amount_total = total


class InvoiceConciliationLineWizard(models.TransientModel):
    _name = "invoice.conciliation.line.wizard"
    _description = "Lineas de Asiento de Cruce"

    validate = fields.Boolean('Validar')
    conciliation_id = fields.Many2one('invoice.conciliation.wizard', string="Asientos de Cruce")
    move_line_id = fields.Many2one('account.move.line', string="Apuntes Contables")
    name = fields.Char('Nombre', related='move_line_id.name')
    move = fields.Char('Asiento Contable', related='move_line_id.move_id.name')
    currency_id = fields.Many2one('res.currency', related='move_line_id.currency_id')
    total_amount = fields.Monetary(string="Monto total", related='move_line_id.amount_residual',
                                   currency_field='currency_id')
    amount = fields.Monetary(string="Monto a cruzar", currency_field='currency_id')
    account_id = fields.Many2one('account.account', string="Cuenta Contable", related='move_line_id.account_id')
