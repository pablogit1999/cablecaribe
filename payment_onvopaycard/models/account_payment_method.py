# -*- coding: utf-8 -*-
# Desarrollado por FacturaOdooCR.com

from odoo import api, models


class AccountPaymentMethod(models.Model):
    _inherit = 'account.payment.method'

    @api.model
    def _get_payment_method_information(self):
        res = super()._get_payment_method_information()
        res['onvopaycard'] = {'mode': 'unique', 'domain': [('type', '=', 'bank')]}
        return res
