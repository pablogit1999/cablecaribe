# Copyright 2025 Manexware S.A.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

# from odoo import models, fields, api


# class account_payment_order_manex(models.Model):
#     _name = 'account_payment_order_manex.account_payment_order_manex'
#     _description = 'account_payment_order_manex.account_payment_order_manex'

#     name = fields.Char()
#     value = fields.Integer()
#     value2 = fields.Float(compute="_value_pc", store=True)
#     description = fields.Text()
#
#     @api.depends('value')
#     def _value_pc(self):
#         for record in self:
#             record.value2 = float(record.value) / 100

