# Copyright 2025 Manexware S.A.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import models, fields, api
from odoo.exceptions import UserError


class AccountCashboxSession(models.Model):
    _name = 'account.cashbox.session'
    _order = 'opening_date desc'
    _description = 'Cashbox session'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(
        required=True,
        compute='_compute_name',
        store=True,
        readonly=False,
        states={'draft': [('readonly', False)]}
    )
    cashbox_id = fields.Many2one(
        comodel_name='account.cashbox',
        required=True,
        states={'draft': [('readonly', False)]},
        readonly=True
    )
    restrict_users = fields.Boolean(related="cashbox_id.restrict_users")
    user_id = fields.Many2one(
        comodel_name='res.users',
        readonly=True,
        states={'draft': [('readonly', False)]},
        tracking=True,
        default=lambda self: self.env.user,
        store=True)
    opening_date = fields.Datetime(readonly=True, copy=False)
    closing_date = fields.Datetime(readonly=True, copy=False)
    state = fields.Selection(
        selection=[
            ('draft', 'Draft'),
            ('opened', 'Opened'),
            ('closing_control', 'Close control'),
            ('closed', 'Published'),
        ],
        required=True,
        readonly=False,
        tracking=True,
        index=True,
        copy=False,
        default='draft')
    payment_ids = fields.One2many(
        comodel_name='account.payment',
        string='Pagos',
        inverse_name='cashbox_session_id')
    start_balance = fields.Monetary('Saldo Inicial')
    end_balance = fields.Monetary('Saldo Final Contado')
    difference = fields.Monetary(
        string='Diferencia',
        compute='_compute_difference')
    currency_id = fields.Many2one(
        comodel_name='res.currency',
        related='cashbox_id.company_id.currency_id',
        store=True)
    move_id = fields.Many2one(
        comodel_name='account.move',
        string='Asiento Contable')
    company_id = fields.Many2one(related='cashbox_id.company_id', store=True)

    @api.depends('start_balance', 'end_balance')
    def _compute_difference(self):
        for session in self:
            total_payments = sum(session.payment_ids.mapped('amount'))
            expected = session.start_balance + total_payments
            session.difference = (session.end_balance or 0) - expected

    def action_open_session(self):
        """Abrir sesión, validando exclusividad de usuario y caja"""
        self.ensure_one()

        # Validar si el usuario ya tiene otra sesión abierta
        user_open_session = self.env['cashbox.session'].search([
            ('user_id', '=', self.env.uid),
            ('state', '=', 'open'),
            ('id', '!=', self.id)
        ], limit=1)
        if user_open_session:
            raise UserError("No puedes abrir esta sesión. Ya tienes una sesión abierta en la caja %s."
                            % user_open_session.cashbox_id.name)

        # Validar si esta caja ya está abierta por otro usuario
        box_open_session = self.env['cashbox.session'].search([
            ('cashbox_id', '=', self.cashbox_id.id),
            ('state', '=', 'open'),
            ('id', '!=', self.id)
        ], limit=1)
        if box_open_session:
            raise UserError("Esta caja ya tiene una sesión abierta por %s." % box_open_session.user_id.name)

        self.write({
            'state': 'open',
            'open_date': fields.Datetime.now()
        })

    def action_open_latest_session(self):
        """Ir a la última sesión abierta del usuario"""
        session = self.env['cashbox.session'].search([
            ('user_id', '=', self.env.uid),
            ('state', '=', 'open')
        ], limit=1)

        if not session:
            raise UserError("No tienes ninguna sesión abierta.")
        return {
            'type': 'ir.actions.act_window',
            'name': 'Sesión de Caja',
            'res_model': 'cashbox.session',
            'view_mode': 'form',
            'res_id': session.id,
        }

    def action_close_session(self):
        if self.state != 'open':
            raise UserError("Solo se pueden cerrar sesiones abiertas.")
        return {
            'name': 'Cerrar Sesión de Caja',
            'type': 'ir.actions.act_window',
            'res_model': 'cashbox.close.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_session_id': self.id}
        }

    def action_post_session(self):
        if self.state != 'closed':
            raise UserError("Solo se pueden contabilizar sesiones cerradas.")

        if not self.cashbox_id.bank_journal_id:
            raise UserError("Debe configurar el diario de banco en la caja chica.")

        caja_journal = self.cashbox_id.journal_id
        banco_journal = self.cashbox_id.bank_journal_id

        grouped_payments = {}
        for p in self.payment_ids:
            method = p.payment_method_line_id.name or 'Otro'
            grouped_payments.setdefault(method, 0)
            grouped_payments[method] += p.amount

        move_lines = []

        # Movimiento desde Caja Chica (Crédito) hacia Banco (Débito)
        for method, amount in grouped_payments.items():
            move_lines.append((0, 0, {
                'account_id': caja_journal.default_account_id.id,
                'name': f'Caja Chica {method}',
                'credit': amount,
            }))
            move_lines.append((0, 0, {
                'account_id': banco_journal.default_account_id.id,
                'name': f'Depósito Banco {method}',
                'debit': amount,
            }))

        move = self.env['account.move'].create({
            'journal_id': banco_journal.id,
            'date': fields.Date.today(),
            'ref': f'Arqueo Caja {self.name}',
            'line_ids': move_lines,
        })
        move.action_post()

        self.move_id = move
        self.state = 'posted'