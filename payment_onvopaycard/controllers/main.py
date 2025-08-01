# -*- coding: utf-8 -*-
# Desarrollado por FacturaOdooCR.com

import logging

from odoo import _, http
from odoo.http import request

_logger = logging.getLogger(__name__)


class OnvopayCardController(http.Controller):

    @http.route(['/payment/onvopaycard/s2s/create_json_3ds'], type='json', auth='public', csrf=False)
    def onvopaycard_s2s_create_json_3ds(self, verify_validity=False, **kwargs):

        if not kwargs.get('partner_id'):
            kwargs = dict(kwargs, partner_id=request.env.user.partner_id.id)
        response = False
        error = None
        try:
            response = request.env['payment.provider'].browse(int(kwargs.get('acquirer_id'))).onvopaycard_payment_process(kwargs)
            
        except Exception as e:
            error = str(e)
        if not response:
            res = {
                'result': False,
                'error': error,
            }
            return res
        if response.get('type', False) == 'OnvoAPIError':
            error = "{} {}".format(response.get('code', ''), response.get('message', ''))
            response.update({'error': error})
            return response
        request.env['payment.transaction'].sudo()._handle_notification_data('onvopaycard', response)

