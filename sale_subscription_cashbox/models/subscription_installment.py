# -*- coding: utf-8 -*-
from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import models, fields, api, Command
from odoo.exceptions import UserError
from lxml import etree

from odoo.release import description
from odoo.tools import float_compare, float_round, float_is_zero, format_datetime
from odoo.addons.smartolt_connector.models.connection import ConnectionSmartoltApi




class SubscriptionInstallment(models.Model):
    _inherit = "subscription.installment"


    def action_return(self):
        return {
            'type': 'ir.actions.act_window',
            'name': 'Devolución',
            'res_model': 'return.wizard',  # nombre del modelo del wizard
            'view_mode': 'form',
            'view_id': self.env.ref('sale_subscription_cashbox.view_return_wizard_form').id,
            'target': 'new',  # importante para abrir como popup
            'context': {
                'default_subscription_installment_id': self.id,
            }
        }