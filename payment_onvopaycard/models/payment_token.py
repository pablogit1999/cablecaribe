# -*- coding: utf-8 -*-
# Desarrollado por FacturaOdooCR.com
from odoo import api, fields, models
   

class OnvopayPaymentToken(models.Model):
    _inherit = 'payment.token'
    
    save_token = fields.Selection(
        related='provider_id.save_token', required=False)
    
    autopay = fields.Boolean(string = "Cargo Automático", required = False)