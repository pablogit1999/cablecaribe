# -*- coding: utf-8 -*-
# Desarrollado por FacturaOdooCR.com

from odoo import _, api, models, fields
from odoo.exceptions import ValidationError

from .. import onvopay
import logging

_logger = logging.getLogger(__name__)

class OnvopayCardPaymentTransaction(models.Model):
    _inherit = 'payment.transaction'

    onvopaycard_txnid = fields.Char('ID Transacción Tarjeta')
    onvopaycard_txcurrency = fields.Char('Moneda Tarjeta')

    def _send_payment_request(self):
        """ Override of payment to simulate a payment request.

        Note: self.ensure_one()

        :return: None
        """
        super()._send_payment_request()
        if self.provider_id.code != 'onvopaycard':
            return

        
        self._handle_notification_data('onvopaycard', {'reference': self.reference})

    @api.model
    def _get_tx_from_notification_data(self, provider_code, notification_data):
        """ Override of payment to find the transaction based on onvopay data.

        :param str provider: The provider of the acquirer that handled the transaction
        :param dict data: The onvopay feedback data
        :return: The transaction if found
        :rtype: recordset of `payment.transaction`
        :raise: ValidationError if the data match no transaction
        """


        tx = super()._get_tx_from_notification_data(provider_code, notification_data)
        if provider_code != 'onvopaycard':
            return tx

        reference = notification_data.get('reference')
        
        tx = self.search([('reference', '=', reference), ('provider_code', '=', 'onvopaycard')])
        if not tx:
            raise ValidationError(
                "Test: " + _("No hay una trasacción con la referencia: %s.", reference)
            )
        return tx

    def _process_notification_data(self, notification_data):
        """ Override of payment to process the transaction based on onvopay data.

        Note: self.ensure_one()

        :param dict data: The onvopay feedback data
        :return: None
        :raise: ValidationError if inconsistent data were received
        """

        
        super()._process_notification_data(notification_data)
        if self.provider_code != "onvopaycard":
            return

        if notification_data.get('status') == 'active':
            self.onvopaycard_s2s_do_transaction(notification_data)
            #self.partner_id.payment_methods_id = 2
        
        
        if notification_data.get('autopay') == True:
            
            
            card = notification_data.get('card')
            name = 'Tarjeta: **** %s - %s' % (card.get('last4'), card.get('holderName'))
            
            if notification_data.get('status') == 'active':
            
                datos_token = {
                    'provider_id': self.provider_id.id,
                    'payment_details': name,
                    'partner_id': self.partner_id.id,
                    'provider_ref': notification_data.get('id'),
                    'payment_method_id': self.payment_method_id.id,
                    # 'verified': True,
                    'autopay': True,
                }
                token = self.env['payment.token'].create(datos_token)
                self.token_id = token.id
        
            return
        
    def onvopaycard_s2s_do_transaction(self, data):
        
        key = self.provider_id.onvopaycard_secret_key
        amount=self.amount
        currency=self.currency_id.name
        description = data.get('reference')
        paymentMethod = data.get('paymentMethod')
        
        
        
        crear_intension = onvopay.ApiOnvopayCard._crear_intencion_pago(key,amount,currency,description)
        

        if crear_intension.get('status') == "requires_payment_method":
            
            confirmar_intencion = onvopay.ApiOnvopayCard._confirmar_intencion_pago(key,crear_intension.get('id'),paymentMethod)
            

            return self._onvopaycard_s2s_validate(confirmar_intencion)
        
        elif crear_intension.get('status') == "canceled":
            error = crear_intension.get('status')
            self.write({
                'provider_reference': crear_intension.get('id'),
            })
            
            return self._set_error(error)
        else:
            error = crear_intension.get('status')
            self.write({
                'provider_reference': crear_intension.get('id'),
            })
            
            return self._set_error(error)
        
    def _onvopaycard_s2s_validate(self, result):
        
      
        if result.get('status') == "requires_payment_method":
            error = "Validando pago"
                            
            charges = result.get('charges')
            status = charges[0]
            status_status =  status['status']
            

            if status_status == 'pending':
                if not self.onvopaycard_txnid:
                    self.write({
                            'onvopaycard_txnid': result.get('id'),
                            'onvopaycard_txcurrency': self.currency_id.name,
                        })
                
                return self._set_pending()
            elif status_status == 'declined':
                if not self.onvopaycard_txnid:
                    self.write({
                            'onvopaycard_txnid': result.get('id'),
                            'onvopaycard_txcurrency': self.currency_id.name,
                        })
                
                return self._set_error("Pago declinado")
            
            elif status_status == 'failed':
                if not self.onvopaycard_txnid:
                    self.write({
                            'onvopaycard_txnid': result.get('id'),
                            'onvopaycard_txcurrency': self.currency_id.name,
                        })
                
                return self._set_error("Pago declinado")
            else:
                
                return self._set_error("No identificado!")

        
        elif result.get('status') == "succeeded":
            
            key = self.provider_id.onvopaycard_secret_key
            result = onvopay.ApiOnvopayCard._consultar_intencion_pago(key,result.get('id'))
            
            balanceTransaction = result.get('balanceTransaction')
            if balanceTransaction:
                fee =  balanceTransaction['fee']
                fees = fee / 100
            
            self.write({
                    'onvopaycard_txnid': result.get('id'),
                    'onvopaycard_txcurrency': self.currency_id.name,
                    'provider_reference': result.get('id'),
                    # 'fees': fees
                })
            
            return self._set_done()
        
        elif result.get('status') == "pending":
            self.write({
                    'onvopaycard_txnid': result.get('id'),
                    'onvopaycard_txcurrency': self.currency_id.name,
                })
            
            return self._set_pending()

        elif result.get('statusCode') == "404":
            error = result.get('message')
            self.write({
                'provider_reference': result.get('id'),
            })
            
            return self._set_error(error)

        else:
            error = result.get('status')
            self.write({
                'provider_reference': result.get('id'),
            })
            
            return self._set_error(error)
        
    def _onvopaycard_search(self, key, transaction):
        trans = self.env['payment.transaction'].search([('id', '=', transaction)])
        consultar_intension = onvopay.ApiOnvopayCard._consultar_intencion_pago(key,trans.onvopaycard_txnid)
        return consultar_intension
        
    @api.model   
    def _onvopaycard_process(self):
        onvopay = self.env['payment.provider'].search([('code', '=', 'onvopaycard')])
        transacciones_onvopay = self.env['payment.transaction'].search([('provider_id', '=',int(onvopay)),
                                                        ('state', 'in', ['draft', 'pending'])])
        
        key = onvopay.onvopaycard_secret_key
        for transaction in transacciones_onvopay:
            result = transaction._onvopaycard_search(key,transaction.id)
            transaction._onvopaycard_s2s_validate(result)
            
    def action_post(self):
        res = super(OnvopayCardPaymentTransaction,self).action_post()
        template_id = self.env.ref('payment_onvopaycard.onvopaycard_payment_received')
        if template_id:
            #if request.env['ir.config_parameter'].sudo().get_param('payment_mail_notify'):
            for payment in self:
                if payment.payment_type == 'inbound' and payment.partner_type == 'customer':
                    try:
                        template_id.send_mail(payment.id)
                    except Exception as e:
                        _logger.info('+++++++++++++++++++++++')
                        _logger.info('ERROR!: %s', e)
                        _logger.info('+++++++++++++++++++++++')
                    raise ValidationError(_('Falló enviar correo de pago'))
        return res            