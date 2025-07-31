# -*- coding: utf-8 -*-
from odoo import http

# class InvoiceConciliation(http.Controller):
#     @http.route('/invoice_conciliation/invoice_conciliation/', auth='public')
#     def index(self, **kw):
#         return "Hello, world"

#     @http.route('/invoice_conciliation/invoice_conciliation/objects/', auth='public')
#     def list(self, **kw):
#         return http.request.render('invoice_conciliation.listing', {
#             'root': '/invoice_conciliation/invoice_conciliation',
#             'objects': http.request.env['invoice_conciliation.invoice_conciliation'].search([]),
#         })

#     @http.route('/invoice_conciliation/invoice_conciliation/objects/<model("invoice_conciliation.invoice_conciliation"):obj>/', auth='public')
#     def object(self, obj, **kw):
#         return http.request.render('invoice_conciliation.object', {
#             'object': obj
#         })