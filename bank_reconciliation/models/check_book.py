# -*- encoding: utf-8 -*-

from odoo import models, fields, api, netsvc
from odoo.tools.translate import _
from odoo.exceptions import UserError, ValidationError, RedirectWarning

_DRAFT_STATES = {
    'draft': [('readonly', False)],
}

_REVIEW_STATES = {
    'review': [('readonly', False)],
}
_ACTIVE_STATES = {
    'draft': [('readonly', False)],
}


class CheckBook(models.Model):
    '''
    Check Book
    '''
    _name = 'check.book'
    _description = 'Chequera'
    _rec_name = 'number'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    @api.depends('from_number', 'to_number')
    def _get_qty_check(self):
        self.qty_check = (self.to_number and self.to_number + 1 or 0) - (self.from_number or 0)

    @api.depends('check_note_ids.state')
    def _get_qty_check_active(self):
        qty_active = self.check_note_ids and (len([c.id for c in self.check_note_ids if c.state == 'active'])) or 0
        self.qty_active = qty_active > 0 and qty_active or 0

    @api.depends('check_note_ids.state', )
    def _get_rate_use(self):
        use_rate = 0.0
        total_checks = len(self.check_note_ids)
        checks_active = 0
        for check in self.check_note_ids:
            if check.state == 'active':
                checks_active += 1
        if total_checks > 0:
            use_rate = 1 - (checks_active / total_checks)
        self.use_rate = use_rate

    number = fields.Char(string=u'Número de Chequera',
                         index=True, required=True, readonly=True, tracking=True)
    journal_id = fields.Many2one('account.journal', string=u'Cuenta Bancaria', domain=[('type', '=', 'bank')],
                                 required=True, readonly=True, tracking=True)

    bank_id = fields.Many2one('res.bank', string=u'Banco', related="journal_id.bank_id",
                              required=False, readonly=True, store=False)
    company_id = fields.Many2one('res.company', string=u'Compañía',
                                 required=False, readonly=False,
                                 default=lambda self: self.env['res.company']._company_default_get('check.book'))
    from_number = fields.Integer(string=u'Desde el Número',
                                 readonly=True, required=False, tracking=True)
    to_number = fields.Integer(string=u'Hasta el Número',
                               readonly=True, required=False, tracking=True)
    padding = fields.Integer(string=u'Relleno',
                             readonly=True, required=False, default=9, tracking=True)
    qty_check = fields.Integer(string=u'Cantidad de Cheques', readonly=True, store=True, compute='_get_qty_check')
    qty_active = fields.Integer(string=u'Cantidad de Cheques Activos', readonly=True, store=True,
                                compute='_get_qty_check_active')
    use_rate = fields.Float(u'% de Uso', digits="Account",
                            readonly=True, store=False, compute='_get_rate_use')
    state = fields.Selection([
        ('draft', u'Borrador'),
        ('review', u'Revisado'),
        ('active', u'Activo'),
        ('done', u'Cerrado'),
        ('hibernate', u'Inactivo'),
        ('cancel', u'Cancelado'),
    ], string=u'Estado', readonly=True, default='draft')

    date_activate = fields.Date(string=u'Fecha de Activación',
                                readonly=True, required=False, index=True, copy=False)
    notes = fields.Char(string=u'Notas', index=True,
                        required=False, readonly=False)
    cancel_reason = fields.Selection([
        ('lost', u'Perdida'),
        ('fisical_damage', u'Daño Físico'),
        ('other', u'Otra Razón'),
    ], string='Cancel Reason', readonly=True)
    cancel_description = fields.Char(string=u'Otra Razón de Cancelación', index=False,
                                     required=False, readonly=True,
                                     help=u"")
    check_note_ids = fields.One2many('check.note', 'check_book_id', string=u'Cheques',
                                     required=False, readonly=True)

    _sql_constraints = [('number_uniq', 'unique (number, journal_id)',
                         _(u'El número de chequera debe ser único por cuenta bancaria!')), ]

    @api.constrains('from_number', 'to_number')
    def _check_numbers(self):
        if self.from_number < 0 or self.to_number < 0:
            raise ValidationError(_(u"El número de cheques debe ser positivo"))
        if self.from_number > self.to_number:
            raise ValidationError(_(u"El valor desde debe ser mayor que el valor hasta"))

    def action_review(self):
        check_model = self.env['check.note']
        if self.qty_check <= 0:
            raise ValidationError(_(u'La cantidad de cheques debe ser mayor que cero'))
        for check in self.check_note_ids:
            check.with_context({
                'force_unlink': True,
            }).unlink()
        for number in range(self.from_number, self.to_number + 1):
            check_model.create({
                'company_id': self.company_id.id,
                'check_book_id': self.id,
                'number': check_model.fill_padding(number, self.padding)
            })
        return self.write({'state': 'review'})

    def action_reactivate(self):
        for check in self.check_note_ids:
            if check.state == 'hibernate':
                check.write({
                    'state': 'active',
                })
        return self.write({'state': 'active'})

    def action_active(self):
        for check in self.check_note_ids:
            check.write({
                'state': 'active',
            })
        return self.write({'state': 'active'})

    def action_cancel(self):
        for check_book in self:
            if not check_book.cancel_reason:
                raise ValidationError(_(u"Ustes debe asignar una razón de cancelación para continuar"))
            else:
                for check in check_book.check_note_ids:
                    if check.state == 'active':
                        check.write({
                            'cancel_reason': check_book.cancel_reason,
                            'cancel_text': check_book.cancel_description,
                        })
                        check.action_cancel()
        return self.write({'state': 'cancel'})

    def action_hibernate(self):
        for check in self.check_note_ids:
            if check.state == 'active':
                check.write({
                    'state': 'hibernate',
                })
        return self.write({'state': 'hibernate'})

    def action_cancel_to_draft(self):
        for check_book in self:
            for check in check_book.check_note_ids:
                if check.state == 'cancel':
                    check.write({
                        'state': 'draft',
                    })
        return self.write({'state': 'draft'})

    def name_get(self):
        res = []
        for check_book in self:
            name = check_book.number
            if check_book.journal_id:
                name = u"Cuenta: %s Num.: %s" % (check_book.journal_id.name, name)
            res.append((check_book.id, name))
        return res
