# Copyright 2025 Manexware S.A.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import models, fields


class AccountCashbox(models.Model):
    _name = 'account.cashbox'
    _description = 'Cashbox'

    name = fields.Char(required=True, )
    company_id = fields.Many2one(
        comodel_name='res.company',
        required=True,
        default=lambda self: self.env.company)
    journal_ids = fields.Many2one(
        comodel_name='account.journal',
        required=True,
        string='Payment method',
        domain=[('type', 'in', ['bank', 'cash'])],
        check_company=True)
    bank_journal_id = fields.Many2one('account.journal', string='Diario Banco', required=True,
                                      help="Banco destino para depósitos de arqueo")
    restrict_users = fields.Boolean(
        help="If you do not restrict users, any user with access can operate the cash register. The restriction "
             "does not apply to admin users")
    allowed_res_users_ids = fields.Many2many(
        'res.users',
        relation='account_cashbox_users_rel',
        column1='cashbox_id',
        column2='user_id',
        string="Allowed Users",
        compute='_compute_allowed_res_users_ids',
        store=True,
        readonly=False
    )
    session_ids = fields.One2many(
        comodel_name='account.cashbox.session',
        string='cashbox_id')
    sequence_id = fields.Many2one(
        comodel_name='ir.sequence',
        help="Numbering of cash sessions.",
        copy=False,
        check_company=True, )

    def action_create_session(self):
        """Crear sesión nueva validando que no haya otra abierta ni para el usuario ni para la caja"""
        self.ensure_one()

        # Validar si el usuario ya tiene una sesión abierta en cualquier caja
        user_open_session = self.env['cashbox.session'].search([
            ('user_id', '=', self.env.uid),
            ('state', '=', 'open')
        ], limit=1)

        if user_open_session:
            raise UserError(
                "No puedes abrir una nueva sesión. Ya tienes una sesión abierta en la caja %s."
                % user_open_session.cashbox_id.name
            )

        # Validar si esta caja ya tiene una sesión abierta
        box_open_session = self.env['cashbox.session'].search([
            ('cashbox_id', '=', self.id),
            ('state', '=', 'open')
        ], limit=1)

        if box_open_session:
            raise UserError(
                "No puedes abrir una sesión en esta caja. Actualmente está siendo usada por %s."
                % box_open_session.user_id.name
            )

        # Crear sesión en estado borrador
        session = self.env['cashbox.session'].create({
            'name': self.env['ir.sequence'].next_by_code('cashbox.session'),
            'cashbox_id': self.id,
            'user_id': self.env.uid,
            'state': 'draft',
            'start_balance': 0.0,
        })
        return {
            'name': 'Nueva Sesión de Caja',
            'type': 'ir.actions.act_window',
            'res_model': 'cashbox.session',
            'view_mode': 'form',
            'res_id': session.id,
            'target': 'current',
        }

    def action_close_current_session(self):
        """Cerrar la sesión abierta de esta caja"""
        self.ensure_one()

        session = self.env['cashbox.session'].search([
            ('cashbox_id', '=', self.id),
            ('state', '=', 'open'),
            ('user_id', '=', self.env.uid)
        ], limit=1)

        if not session:
            raise UserError("No tienes ninguna sesión abierta en esta caja.")
        return session.action_close_session()