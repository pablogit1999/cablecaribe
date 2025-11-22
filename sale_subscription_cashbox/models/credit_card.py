# -*- encoding: utf-8 -*-

from odoo import models, api, fields


class CreditCard(models.Model):
    _name = 'credit.card'
    _description = 'sri.credit.card'

    code = fields.Char(string=u'Código de Tarjeta de Crédito', size=4, required=True, readonly=False, help=u"",
                       default="07")
    name = fields.Char(string=u'Nombre de Tarjeta de Crédito', size=255, required=True, readonly=False, help=u"", )
    bank_ids = fields.Many2many('res.bank', string='Bancos')

