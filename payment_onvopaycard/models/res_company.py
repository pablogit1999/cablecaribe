# -*- coding: utf-8 -*-
# Desarrollado por FacturaOdooCR.com



from odoo import models, fields


class OnvopaycardCompany(models.Model):
    _name = 'res.company'
    _inherit = ['res.company']

    pay_icon = fields.Binary(string="ONVOPAY: ícono pago en línea", required=False, help="Ícono que va a aparecer en la plantilla de facturación")