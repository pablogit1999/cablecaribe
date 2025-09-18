# -*- coding: utf-8 -*-
# from odoo import http


# class Salespeople(http.Controller):
#     @http.route('/salespeople/salespeople', auth='public')
#     def index(self, **kw):
#         return "Hello, world"

#     @http.route('/salespeople/salespeople/objects', auth='public')
#     def list(self, **kw):
#         return http.request.render('salespeople.listing', {
#             'root': '/salespeople/salespeople',
#             'objects': http.request.env['salespeople.salespeople'].search([]),
#         })

#     @http.route('/salespeople/salespeople/objects/<model("salespeople.salespeople"):obj>', auth='public')
#     def object(self, obj, **kw):
#         return http.request.render('salespeople.object', {
#             'object': obj
#         })

