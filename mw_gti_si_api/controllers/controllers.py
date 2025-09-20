import logging

from odoo import http
from odoo.http import request
from .controller_helper_v17 import ControllerHelperV17
from .invoice import InvoiceImpl

_logger = logging.getLogger(__name__)


class GtiEndpointController(http.Controller):
    _invoice_impl = InvoiceImpl()

    def __init__(self):
        self._controller_helper = ControllerHelperV17()

    @http.route(route=['/api/Conectividad/ConsultaFactura'], type='json', auth='public', methods=['POST'])
    def get_invoice(self, **post):
        params = self._controller_helper.preprocess_request(request)
        headers = self._controller_helper.preprocess_headers(request)
        return self._invoice_impl.consulta_factura(headers=headers, params=params, env=request.env)

    @http.route(route='/api/Conectividad/ConsultaNombre', type='json', auth='public', methods=['POST'], csrf=False)
    def get_partner_name(self, **post):
        params = self._controller_helper.preprocess_request(request)
        headers = self._controller_helper.preprocess_headers(request)
        return self._invoice_impl.consulta_nombre(headers=headers, params=params, env=request.env)

    @http.route(route='/api/Conectividad/ConsultaRubros', type='json', auth='public', methods=['POST'], csrf=False)
    def get_invoice_lines(self, **post):
        params = self._controller_helper.preprocess_request(request)
        headers = self._controller_helper.preprocess_headers(request)
        return self._invoice_impl.consulta_rubros(headers=headers, params=params, env=request.env)

    @http.route(route='/api/Conectividad/Pagar', type='json', auth='public', methods=['POST'], csrf=False)
    def pay_bill(self, **post):
        params = self._controller_helper.preprocess_request(request)
        headers = self._controller_helper.preprocess_headers(request)
        return self._invoice_impl.pagar(headers=headers, params=params, env=request.env)

    @http.route(route='/api/Conectividad/Reversar', type='json', auth='public', methods=['POST'], csrf=False)
    def reverse_payment(self, **post):
        params = self._controller_helper.preprocess_request(request)
        headers = self._controller_helper.preprocess_headers(request)
        return self._invoice_impl.reversar(headers=headers, params=params, env=request.env)

