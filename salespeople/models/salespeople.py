# -*- coding: utf-8 -*-
from odoo import models, fields, api

class Salespeople(models.Model):
    _name = 'salespeople'
    _description = 'Sales People - Read Only Sale Subscriptions'
    _inherit = 'sale.order'
    _table = 'sale_order'
    _auto = False