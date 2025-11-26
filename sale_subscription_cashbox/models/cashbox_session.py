from odoo import models, fields, api, Command, _
from odoo.exceptions import UserError
from collections import defaultdict


class CashboxSession(models.Model):
    _name = 'cashbox.session'
    _description = 'Caja Chica de Servicios'

    name = fields.Char(string="Sesión", required=True, copy=False, readonly=True, index=True, default='/')
    user_id = fields.Many2one('res.users', string="Responsable", default=lambda self: self.env.user)
    state = fields.Selection([
        ('draft', 'Borrador'),
        ('open', 'Abierta'),
        ('closed', 'Cerrada'),
        ('posted', 'Contabilizada')
    ], default='draft')
    date_open = fields.Datetime("Fecha Apertura")
    date_close = fields.Datetime("Fecha Cierre")
    start_balance = fields.Monetary("Saldo Inicial")
    end_balance = fields.Monetary("Saldo Final Real")
    currency_id = fields.Many2one('res.currency', default=lambda self: self.env.company.currency_id)
    payment_ids = fields.One2many('account.payment', 'cashbox_session_id', string="Pagos")
    difference = fields.Monetary("Diferencia", compute="_compute_difference")
    deposit_journal_id = fields.Many2one(
        'account.journal',
        string="Diario de Depósito",
        required=False,
        default=lambda self: self.env['cashbox.cashier_journal'].search([('user_id', '=', self.env.user.id)],
                                                                        limit=1).deposit_journal_id.id if self.env[
            'cashbox.cashier_journal'].search([('user_id', '=', self.env.user.id)], limit=1) else False,
        help="Diario donde se registrará el asiento de cierre (por ejemplo, Banco o Caja General)."
    )
    cash_journal_id = fields.Many2one(
        'account.journal',
        string="Diario de Caja Chica",
        required=True,
        default=lambda self: self.env['cashbox.cashier_journal'].search([('user_id', '=', self.env.user.id)], limit=1).journal_id.id if self.env['cashbox.cashier_journal'].search([('user_id', '=', self.env.user.id)], limit=1) else False,
        help="Diario desde el cual se realizan los cobros."
    )
    payments_by_method = fields.Json(
        string="Pagos por Método",
        compute="_compute_payments_by_method"
    )
    expected_balance = fields.Float(string="Saldo Esperado", compute="_compute_payments_by_method")
    cashbox_difference = fields.Float(string="Diferencia de Caja", compute="_compute_payments_by_method")
    cashbox_totals_ids = fields.One2many('cashbox.session.totals', 'cashbox_id', string="Total por Diario")
    subscription_installment_invoice_ids = fields.One2many('subscription.installment.invoice', 'session_id', string="Cuotas")
    invoice_ids = fields.One2many('account.move', 'session_id')
    expenses_ids = fields.One2many('cashbox.expenses', 'session_id')

    @api.model
    def create(self, vals):
        if 'user_id' in vals and 'cash_journal_id' not in vals:
            assignment = self.env['cashbox.cashier_journal'].search([('user_id', '=', vals['user_id'])], limit=1)
            if assignment:
                vals['cash_journal_id'] = assignment.journal_id.id
            else:
                journal_default = self.env['account.journal'].search([('type', '=', 'cash')], limit=1)
                if journal_default:
                    vals['cash_journal_id'] = journal_default.id
                else:
                    raise UserError(
                        "No se encontró ningún diario de caja para asignar. Por favor configura al menos un diario de tipo 'Caja'.")
        if vals.get('name', '/') == '/':
            user = self.env['res.users'].browse(vals.get('user_id')) if vals.get('user_id') else self.env.user
            prefix = (user.login or '').split('@')[0]
            seq = self.env['ir.sequence'].next_by_code('cashbox.session') or ''
            vals['name'] = f"Caja-{prefix}-{seq}"
        return super().create(vals)


    @api.depends('start_balance', 'end_balance', 'payment_ids')
    def _compute_difference(self):
        for session in self:
            total_payments = sum(session.payment_ids.mapped('amount'))
            expected = session.start_balance + total_payments
            session.difference = session.end_balance - expected

    def action_open(self):
        for session in self:
            # Validar si ya hay otra sesión abierta para el mismo usuario
            open_session = self.search([
                ('user_id', '=', session.user_id.id),
                ('state', '=', 'open')
            ], limit=1)
            if open_session:
                raise UserError(
                    f"El usuario {session.user_id.name} ya tiene una sesión de caja abierta ({open_session.name}). Debe cerrarla antes de abrir una nueva.")

            session.write({
                'state': 'open',
                'date_open': fields.Datetime.now()
            })

    def action_close(self):
        if not self.payment_ids:
            raise UserError("No hay pagos registrados para cerrar la sesión.")
        self.write({'state': 'closed', 'date_close': fields.Datetime.now()})

    def action_post(self):
        for session in self:
            if session.state != 'closed':
                raise UserError("La sesión debe estar cerrada para contabilizarse.")

            total_payments = sum(session.payment_ids.mapped('amount'))
            if total_payments <= 0:
                raise UserError("No hay pagos registrados para contabilizar.")

            # Crear asiento contable
            move = self.env['account.move'].create({
                'journal_id': session.deposit_journal_id.id,
                'ref': f'Cierre Caja {session.name}',
                'line_ids': [
                    (0, 0, {
                        'account_id': session.cash_journal_id.default_account_id.id,
                        'credit': total_payments,
                        'name': f'Cierre Caja {session.name} - Salida Caja Chica',
                    }),
                    (0, 0, {
                        'account_id': session.deposit_journal_id.default_account_id.id,
                        'debit': total_payments,
                        'name': f'Cierre Caja {session.name} - Depósito',
                    }),
                ]
            })
            move.action_post()

            session.state = 'posted'

    def action_open_close_wizard(self):
        self.action_create_totals()
        self.ensure_one()
        if self.state != 'open':
            raise UserError("Solo puede cerrar una sesión abierta.")
        return {
            'name': 'Cierre de Caja',
            'type': 'ir.actions.act_window',
            'res_model': 'cashbox.session',
            'view_id' : self.env.ref("sale_subscription_cashbox.cashbox_session_closing_form").id,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_session_id': self.id},
        }

    @api.depends('payment_ids.amount', 'payment_ids.journal_id', 'start_balance', 'end_balance')
    def _compute_payments_by_method(self):
        for session in self:
            data = defaultdict(float)
            for p in session.payment_ids:
                data[p.journal_id.name] += p.amount
            session.payments_by_method = [{"method": k, "total": v} for k, v in data.items()]
            session.expected_balance = session.start_balance + sum(data.values())
            session.cashbox_difference = session.end_balance - session.expected_balance

    def action_process_sales_simple(self):
        """Abrir wizard simple para procesar cobro"""
        self.ensure_one()
        if self.state != 'open':
            raise UserError("Solo puedes procesar cobros en una sesión abierta.")

        return {
            'name': 'Procesar Cobro',
            'type': 'ir.actions.act_window',
            'res_model': 'simple.sales.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_session_id': self.id},
        }

    def action_open_subscription_wizard(self):
        """Abrir wizard de gestión de cuotas de suscripción"""
        return {
            'name': 'Gestionar Cuotas de Suscripción',
            'type': 'ir.actions.act_window',
            'res_model': 'subscription.installment.invoice',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_session_id': self.id,
            }
        }

    def action_create_totals(self):
        for record in self:
            totals = defaultdict(float)
            cash_journal = self.env['account.journal'].search([('use_in_cashbox', '=', True),('type','=', 'cash')], limit=1)
            if not cash_journal:
                raise UserError("No hay diario de efectivo configurado para caja chica.")
            totals[cash_journal.id] = record.start_balance
            for p in record.payment_ids:
                totals[p.journal_id.id] += p.amount
            total_expense = 0
            for expense in record.expenses_ids:
                total_expense += expense.amount
            totals[cash_journal.id] -= total_expense

            # record.cashbox_totals_ids = Command.clear()
            new_totals = []
            new_totals.append(Command.clear())
            for data in totals:
                real = totals[data]
                if cash_journal.id == data:
                    real = 0
                new_totals.append(Command.create({
                    'journal_id': data,
                    'theoretical_total': totals[data],
                    'real_total': real,
                }))
            record.write({'cashbox_totals_ids':new_totals})

    def action_confirm_close(self):
        for record in self:
            record.action_close()

    def action_open_isp_report_wizard(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Reporte de Cierre ISP"),
            "res_model": "cashbox.session.report.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_session_id": self.id},
        }


class CashboxSessionTotals(models.Model):
    _name = "cashbox.session.totals"

    cashbox_id = fields.Many2one("cashbox.session", ondelete="cascade")
    journal_id = fields.Many2one("account.journal", string="Forma de pago")
    theoretical_total = fields.Monetary("Valor teórico")
    real_total = fields.Monetary("Valor real")
    difference = fields.Monetary(string="Diferencia" ,compute="compute_difference", store=True)
    company_id = fields.Many2one(
        'res.company', required=True, default=lambda self: self.env.company
    )
    currency_id = fields.Many2one("res.currency", related="company_id.currency_id")

    @api.depends('real_total', 'theoretical_total')
    def compute_difference(self):
        for record in self:
            record.difference = record.theoretical_total - record.real_total
