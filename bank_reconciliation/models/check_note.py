# -*- encoding: utf-8 -*-

from odoo import models, fields, api, netsvc
from odoo.tools.translate import _
import time
from odoo.exceptions import ValidationError, RedirectWarning, UserError
from num2words import num2words


class CheckNote(models.Model):
    '''
    Check Note
    '''
    _name = 'check.note'
    _description = 'Check Note'
    _rec_name = 'number'

    _inherit = ['mail.thread', 'mail.activity.mixin']

    @api.depends(
        'payment_id',
        'payment_id.partner_id',
    )
    def _get_partner(self):
        partner_id = None
        for record in self:
            if record.payment_id:
                partner_id = record.payment_id.partner_id.id
            record.partner_id = partner_id

    @api.depends()
    def _get_amount_text(self):
        for record in self:
            amount_text = ''
            if record.amount:
                numero = str(record.amount)
                num = numero.split(".")
                n1 = num2words(int(num[0]), lang="es").upper()
                n2 = num[1]
                amount_text = n1 + " " + n2 + " /100"
            record.amount_text = amount_text

    amount_text = fields.Char(string=u'Monto en Letras', index=False,
                              store=False, compute='_get_amount_text', help=u"")
    number = fields.Char(string='Número', index=True, required=False, readonly=True)
    check_book_id = fields.Many2one('check.book', string='Chequera', required=True, readonly=True, ondelete="cascade")
    # bank_id = fields.Many2one('res.bank', string='Banco', related="check_book_id.bank_id",
    #                           required=False, readonly=True, store=False)
    journal_id = fields.Many2one('account.journal', string='Cuenta Bancaria', related="check_book_id.journal_id",
                                 required=False, readonly=True, store=True, compute='_get_accounting_bank')
    amount = fields.Float('Cantidad', digits="Account", readonly=True, required=False,
                          tracking=True)
    payment_id = fields.Many2one('account.payment', string='Pago', required=False, readonly=True, ondelete="restrict",
                                 tracking=True)
    beneficiary = fields.Char(string='Beneficiario', index=True, required=False, readonly=True,
                              tracking=True)
    print_numbers = fields.Integer(string='Números Impresos', readonly=True, required=False)
    date_emission = fields.Date(string='Fecha de Emisión', readonly=True, required=False, index=True, copy=False,
                                tracking=True)
    date_release = fields.Date(string='Fecha de Envío', readonly=True, required=False, index=True, copy=False,
                               tracking=True)
    date_print = fields.Date(string='Fecha de Impresión', readonly=True, required=False, index=True, copy=False,
                             tracking=True)
    date_done = fields.Date(string='Fecha de Realizado', readonly=True, required=False, index=True, copy=False,
                            tracking=True)
    date_delivery = fields.Date(string='Fecha de Entrega', readonly=True, required=False, index=True, copy=False,
                                tracking=True)
    cancel_reason = fields.Selection([
        ('print', 'Error de impresión'),
        ('lost', 'Pérdida o extravío'),
        ('fisical_damage', 'Daño físico'),
        ('unpaid', 'No se realiza el pago'),
        ('returned', 'Cheque devuelto'),
        ('expired', 'Caducado'),
        ('other', 'Otro'),
    ], string='Motivo de Cancelación', readonly=True,
        tracking=True)
    policy_check_accounting = fields.Selection([
        ('account', u'Contabilizar'),
        ('no_account', u'No Contabilizar'),
    ], default=lambda self: self.env.user.company_id.policy_check_accounting, )
    cancel_text = fields.Char(string=u'Razón de cancelación', index=False,
                              required=False, readonly=False, help=u"")
    state = fields.Selection([
        ('draft', 'Borrador'),
        ('review', 'Revisión'),
        ('active', 'Activo'),
        ('assigned', 'Asignado'),
        ('delivered', 'Entregado'),
        ('hibernate', 'Hibernado'),
        ('done', 'Realizado'),
        ('cancel', 'Anulado'),
    ], string='State', readonly=True, default='draft', tracking=True)
    partner_id = fields.Many2one('res.partner', string='Empresa', required=False, readonly=True, store=True,
                                 compute='_get_partner')
    # city_id = fields.Many2one('res.state.city', string=u'Ciudad de Emisión', related='payment_id.city_id', store=True)
    move_id = fields.Many2one('account.move', string=u'Movimiento Contable',
                              required=False, readonly=False, help=u"")
    company_id = fields.Many2one('res.company', string='Compañía', related="check_book_id.company_id", store=True)
    delivered_to = fields.Char(string='Entregado a', required=False, readonly=False, help='Persona que recibe cheque', tracking=True)

    _sql_constraints = [('number_uniq', 'unique (number, check_book_id)', _(u'Número de cheque '
                                                                            u'debe ser único por chequera')), ]

    @api.constrains('date_emission', 'date_release', 'date_done')
    def _check_dates(self):
        if self.date_release and self.date_emission and self.date_emission > self.date_release:
            raise ValidationError(_(u"La fecha de postfechado %s no puede ser menor que la fecha de emisión %s") % (
            self.date_release, self.date_emission))
        if self.date_done and self.date_emission and self.date_emission > self.date_done:
            raise ValidationError(_(u"La fecha de efectivización %s no puede ser menor que la fecha de emisión %s") % (
            self.date_done, self.date_emission))

    @api.model
    def fill_padding(self, number, padding):
        return str(number).rjust(padding, '0')

    def action_cancel(self):
        for check in self:
            if check.state != 'active' and check.payment_id and not self.env.context.get('cancel_by_document', False):
                raise ValidationError(_(u'Usted puede cancelar un cheque solo en estado activo, '
                                        u'para cancelar un cheque asignado debe de anular primero '
                                        u'el documento %s') % (check.payment_id.display_name))
            if not check.cancel_reason:
                if self.env.context.get('check_cancel_reason', ''):
                    check.write({'cancel_reason': self.env.context.get('check_cancel_reason', '')})
                else:
                    raise ValidationError(_(u'Debe seleccionar una razón para cancelar'))
            if check.cancel_reason == 'other' and not check.cancel_text:
                if self.env.context.get('check_cancel_text', ''):
                    check.write({'cancel_text': self.env.context.get('check_cancel_text', '')})
                else:
                    raise ValidationError(_(u'You must input a cancel reason text'))
            if check.move_id:
                move = check.move_id
                move.line_ids.remove_move_reconcile()
                move.button_cancel()
                check.write({
                    'move_id': None,
                })
                move.unlink()
        return self.write({'state': 'cancel'})

    def action_revert_done(self):
        for check in self:
            if check.move_id:
                move = check.move_id
                move.line_ids.remove_move_reconcile()
                move.button_cancel()
                check.write({
                    'move_id': None,
                    'date_done': False,
                })
                move.unlink()
            else:
                check.write({
                    'date_done': False,
                })
        return self.write({'state': 'assigned'})

    def action_done(self):
        am_model = self.env['account.move']
        aml_model = self.env['account.move.line']
        for check in self:
            if check.policy_check_accounting == 'no_account':
                check.write({
                    'state': 'done',
                })
            else:
                if not check.payment_id.journal_id.postpone_account_id:
                    raise UserError(_(u'Debe configurar la cuenta contable de cheques postfechados del diario %s') % (
                        check.payment_id.journal_id.display_name))
                if check.payment_id:
                    for move in check.payment_id.move_line_ids:
                        if move.credit > 0 and move.account_id.id == check.payment_id.journal_id.postpone_account_id.id:
                            new_am = am_model.create({
                                'journal_id': check.payment_id.journal_id.id,
                                'ref': u'Giro de Cheque: %s' % (check.display_name),
                                'date': check.date_done,
                            })
                            concile_line = aml_model.with_context(check_move_validity=False).create({
                                'name': check.payment_id.display_name,
                                'partner_id': move.partner_id.id,
                                'debit': move.credit,
                                'account_id': move.account_id.id,
                                'move_id': new_am.id,
                                'analytic_account_id': check.payment_id.account_analytic_id.id,
                            })
                            contra_line = aml_model.with_context(check_move_validity=False).create({
                                'name': check.payment_id.display_name,
                                'partner_id': move.partner_id.id,
                                'credit': move.credit,
                                'account_id': check.payment_id.journal_id.default_credit_account_id.id,
                                'move_id': new_am.id,
                                'analytic_account_id': check.payment_id.account_analytic_id.id,
                            })
                            if not move.full_reconcile_id and not concile_line.full_reconcile_id:
                                (move + concile_line).reconcile()
                            new_am.post()
                            check.write({
                                'state': 'done',
                                'move_id': new_am.id,
                            })
                            break

    def action_print(self):
        self.ensure_one()
        for check in self:
            if check.bank_id and check.payment_id:
                payment = check.payment_id
                return self.env.ref('account_report_ec.check_printing_report').report_action(payment)
            # if check.bank_id and check.bank_id.report_id:
            #     return check.bank_id.report_id.with_context(discard_logo_check=True).report_action(self, config=False)
            # else:
            #     raise ValidationError(_('You must configure check report in bank %s' % check.bank_id.name))

    def action_reactivate(self):
        self.payment_id = None
        self.beneficiary = None
        self.amount = 0.0
        self.city_id = None
        self.date_print = False
        self.date_emission = False
        self.date_release = False
        self.state = 'active'

    def action_delivery(self):
        for record in self:
            record.state = 'delivered'
            record.date_delivery = fields.Date.context_today(self)

    def action_anular(self):
        for record in self:
            record.state = 'cancel'

    def set_date_print(self):
        for record in self:
            if not record.date_print:
                record.date_print = fields.Date.today()

    def unlink(self):
        for check in self:
            if check.state not in ('draft',):
                raise ValidationError(_(u'No puede eliminar un cheque que no esta en estado borrador'))
        return super(CheckNote, self).unlink()
