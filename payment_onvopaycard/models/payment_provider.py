# -*- coding: utf-8 -*-
# Desarrollado por FacturaOdooCR.com
import re
import logging


from odoo.exceptions import ValidationError

from odoo import api, fields, models, _
from .. import onvopay

from datetime import datetime, timedelta


_logger = logging.getLogger(__name__)

def _context_mail_templates(env):
    return env['payment.provider']._context_mail_templates()

class OnvopayPartner(models.Model):
    _inherit = 'res.partner'
    
    onvopay_id = fields.Char(string='Cliente Onvopay', groups='base.group_user', required=False, copy=False)

    def _crear_onvopay(self, key):

        for partner in self:
            name = partner.name or 'Cliente'
            description = "ID:" + str(partner.id)
            email = partner.email or ''
            
            if partner.phone:
                phone = self._onvopay_fix_phone(partner.phone)
            else:
                phone = ''
                
            #city = partner.county_id.name or ''
            country = partner.country_id.code or ''
            line1 = partner.street or ''
            line2 = partner.street2 or ''
            postalCode = partner.zip or ''
            state = partner.state_id.name or ''
            
            city = ''
            country = ''
            line1 = ''
            line2 = ''
            postalCode = ''
            state = ''
            
            
            cliente_onvo = onvopay.ApiOnvopayCard._crear_cliente(key, 
                                                             partner.id, 
                                                             name, 
                                                             description, 
                                                             email, 
                                                             phone, 
                                                             city,
                                                             country, 
                                                             line1, 
                                                             line2, 
                                                             postalCode, 
                                                             state)
            

            partner.onvopay_id = cliente_onvo.get('id')
            return cliente_onvo

        
    def _onvopay_fix_phone(self, phone):
        
        telefono = re.sub("[^0-9]", "", phone)
        largo = len(telefono)
        inicio1 = telefono[:3]
        
        tmp = ''
        if largo == 8:
            tmp = "+506" + telefono
        elif inicio1 == '506' and largo == 11:
            tmp = '+' + telefono
        else:
            tmp = ''


        return tmp
    
class PaymentProvider(models.Model):
    _inherit = 'payment.provider'

    code = fields.Selection(selection_add=[('onvopaycard', 'Onvo PAY Tarjetas')], ondelete={'onvopaycard': 'set default'})
    onvopaycard_metodopago = fields.Char(string='Método de pago',  default='mobile_number', required_if_provider='onvopaycard', groups='base.group_user')
    onvopaycard_secret_key = fields.Char('Llave Secreta', required_if_provider='onvopaycard', groups='base.group_user')
    onvopaycard_public_key = fields.Char('Llave Pública', required_if_provider='onvopaycard', groups='base.group_user')
        
    onvopaycard_enviar_mensaje_reintento = fields.Boolean('Enviar mensaje si falla el intento de cargo', groups='base.group_user')
    onvopaycard_enviar_mensaje_fallido = fields.Boolean('Enviar mensaje si falla el cargo luego de todos los intentos', groups='base.group_user')
    
    save_token = fields.Selection(
        [
            ('on', 'Activo'),
            ('off', 'Inactivo'),
        ], string='Crear token para cargo automático', default='off', required=False)
      
    
    pay_retry_mail_template_id = fields.Many2one(
        string='Plantilla de mensaje de reinitento de cargo automático',
        comodel_name='mail.template',
        default=lambda s: s._default_pay_retry_mail_template_id(),
        domain="[('model', '=', 'account.move')]",
        context=_context_mail_templates,
        help="Si el cargo automático falla se enviará esta notificación y "
             "se reintentará nuevamente generar el cargo al "
             "cliente.",
    )
    pay_fail_mail_template_id = fields.Many2one(
        string='Plantilla de mensaje de fallo en cargo automático',
        comodel_name='mail.template',
        default=lambda s: s._default_pay_fail_mail_template_id(),
        domain="[('model', '=', 'account.move')]",
        context=_context_mail_templates,
        help="Si alcansa el número máximo de intentos de cargo y este automático falla, este mensaje será enviado "
             "indicando al cliente que no se ha completado el cargo",
    )

    auto_pay_retries = fields.Integer(
        default=3,
        string='Cantidad de veces por defecto que se intentara realizar un cargo',
        help="Cantidad de veces que se va a intentar realizar el cargo "
             "antes de darlo por rechazado."
    )
    auto_pay_retry_hours = fields.Integer(
        default=24,
        string='Cantidad de horas que debe de esperar el sistema antes de intentar realizar el cargo',
        help="Numero de horas que debe de esperar antes de "
             "reintentar generar el cargo.",
    )

    @api.model
    def _default_payment_mail_template_id(self):
        return self.env.ref(
            'onvopaycard.onvopaycard_payment_received',
            raise_if_not_found=False,
        )
    
    @api.model
    def _default_pay_retry_mail_template_id(self):
        return self.env.ref(
            'payment_onvopaycard.onvopaycard_mail_template_auto_pay_retry',
            raise_if_not_found=False,
        )

    @api.model
    def _default_pay_fail_mail_template_id(self):
        return self.env.ref(
            'payment_onvopaycard.onvopaycard_mail_template_auto_pay_fail',
            raise_if_not_found=False,
        )

    @api.model
    def _context_mail_templates(self):
        """ Return a context for use in mail templates. """
        default_model = self.env.ref('account.model_account_move')
        report_template = self.env.ref('account.account_invoices')
        return {
            'default_model_id': default_model.id,
            'default_email_from': "${(object.user_id.email and '%s <%s>' % "
                                  "(object.user_id.name, object.user_id.email)"
                                  " or '')|safe}",
            'default_partner_to': '${object.partner_id.id}',
            'default_lang': '${object.partner_id.lang}',
            'default_auto_delete': True,
            'report_template': report_template.id,
            'report_name': "Documento_${(object.number or '').replace('/','_')}"
                           "_${object.state == 'draft' and 'draft' or ''}",
    
        }
    
    ##############################
    # TARJETAS
    ##############################

    def onvopaycard_s2s_form_validate(self, data):

        error = dict()
        mandatory_fields = ["cc_number", "cc_cvc", "cc_holder_name", "cc_expiry", "cc_brand"]
        mandatory_fields = ["cc_number", "cc_cvc", "cc_holder_name", "cc_expiry"]
        for field_name in mandatory_fields:
            if not data.get(field_name):
                error[field_name] = 'missing'
        
        return False if error else True

    def onvopaycard_s2s_form_process(self, data):
        acquirer_id = self.env['payment.provider'].sudo().browse(int(data.get('acquirer_id')))
        partner = self.env['res.partner'].sudo().browse(int(data.get('partner_id')))

        key = acquirer_id.onvopaycard_secret_key
        #### CLIENTE ONVOPAY
        if partner.onvopay_id:
            customerId = partner.onvopay_id
        else:
           customer = partner._crear_onvopay(key)
           cid = customer.get('id')
           if cid:
               customerId = cid
           else:
               customerId = ''     
                
        try:
            if data['autopay'] == 'on':
                autopay = True
        except Exception:
             autopay = False
        
        number = data['cc_number'].replace(' ','')
        holderName = data['cc_holder_name']
        expMonth = str(data['cc_expiry'][:2])
        expYear = str(data['cc_expiry'][-2:])
        cvv = data['cc_cvc']
        result = onvopay.ApiOnvopayCard._crear_metodo_pago_card(key, customerId ,number,expMonth,expYear,cvv,holderName)

        if result and result.get('status') == 'active':
            # result.update({'autopay': autopay})
            result.update({'reference': data.get('reference')})
            result.update({'paymentMethod': result.get('id')})            
            result.update({'provider_ref': data.get('id')})
            return result
        else:
            _logger.error(result.get('message'))
            ValidationError('No hay una respuesta de comunicación con el sistema')
            return result
    
    def onvopaycard_payment_process(self, data):

         if not self.onvopaycard_s2s_form_validate(data):
             return False
         if not data.get('partner_id'):
             raise ValueError(_('No se encuentra el parámetro cliente que es requerido para crear un método de pago'))
         return self.onvopaycard_s2s_form_process(data)
     
     
class OnvopayAccountMove(models.Model):
    _inherit = 'account.move'
    

    auto_pay_retry_hours = fields.Integer(string="Cantidad de horas antes de intentar nuevamente", required=False, copy=False)
    
    auto_pay_failed = fields.Datetime(string="Cantidad de horas antes de intentar nuevamente ", required=False, copy=False)


    auto_pay_attempts = fields.Integer(string="Cantidad intentos de cargo", required=False, copy=False)
    
    
    def cargo_automatico(self):
        for factura in self:
            
            if factura.amount_residual > 0 and factura.state == 'posted':
                partner_id = factura.partner_id.id    
                partner = self.env['res.partner'].browse(partner_id)

                for token in partner.payment_token_ids:
                    
                    acquirer = token.provider_id
                    key = token.provider_id.onvopaycard_secret_key

                    
                    if token.active == True and token.autopay == True:
                        #VERIFICACIÓN DE ESTADO DE TOKEN
                        token_status = onvopay.ApiOnvopayCard._consultar_metodo_pago_card(key,token.provider_ref)                       
                        if token_status['status'] == 'active':
                            enviar_mensaje_reintento = acquirer.onvopaycard_enviar_mensaje_reintento
                            enviar_mensaje_fallido = acquirer.onvopaycard_enviar_mensaje_fallido
                            template_enviar_reintento = acquirer.pay_retry_mail_template_id
                            template_enviar_fallido = acquirer.pay_fail_mail_template_id
                            auto_pay_retries = acquirer.auto_pay_retries
                            auto_pay_retry_hours = acquirer.auto_pay_retry_hours
                           
                            
                            if not factura.auto_pay_retry_hours:
                                factura.auto_pay_retry_hours = auto_pay_retry_hours
                            now = datetime.now()
                            
                            if factura.auto_pay_retry_hours:
                                if factura.auto_pay_attempts > 0:
                                    retry_delta = timedelta(hours=factura.auto_pay_retry_hours)
                                else:
                                    retry_delta = now
                                    
                                #_logger.info('Reintentar en: %s', retry_delta)
                            
                            if factura.auto_pay_failed:
                                fail_time = fields.Datetime.from_string(factura.auto_pay_failed)
                                #_logger.info('Fecha intento: %s', fail_time)
                                retry_time = fail_time + retry_delta
                                #_logger.info('Fecha reintento: %s', retry_time)
                            else:
                                retry_time = now
                                #_logger.info('Fecha intento: %s', retry_time)
                            
                            if retry_time <= now and factura.auto_pay_attempts <= (auto_pay_retries + 1):
                                factura.auto_pay_failed = retry_time
                                intento = factura.auto_pay_attempts + 1                                
                                if intento <= auto_pay_retries:
                                    factura.auto_pay_attempts =  intento
                                    reference = str(factura.display_name) + "-" + str(intento)
                                    transaction = self.env['payment.transaction'].create({
                                                    'partner_id': factura.partner_id.id,
                                                    'amount': factura.amount_total,
                                                    'token_id': token.id,
                                                    'invoice_ids': [(6, 0, self.ids)],
                                                    'provider_id': acquirer.id,
                                                    'operation': 'online_token',
                                                    'currency_id': factura.currency_id.id,
                                                })
                                    
                                    key = token.provider_id.onvopaycard_secret_key
                                    amount=factura.amount_residual
                                    currency=factura.currency_id.name
                                    description = reference
                                    paymentMethod = token.provider_ref
                                    crear_intension = onvopay.ApiOnvopayCard._crear_intencion_pago(key,amount,currency,description)

                                    if crear_intension.get('status') == "requires_payment_method":                                        
                                        confirmar_intencion = onvopay.ApiOnvopayCard._confirmar_intencion_pago(key,crear_intension.get('id'),paymentMethod)
                                        if confirmar_intencion.get('status') == "requires_payment_method":
                                            error = "Validando pago"
                                                            
                                            charges = confirmar_intencion.get('charges')
                                            status = charges[0]
                                            status_status =  status['status']

                                            if status_status == 'pending':
                                                if not transaction.onvopaycard_txnid:
                                                    transaction.write({
                                                            'onvopaycard_txnid': confirmar_intencion.get('id'),
                                                            'onvopaycard_txcurrency': self.currency_id.name,
                                                        })
                                                
                                                transaction._set_pending()
                                            elif status_status == 'declined':
                                                if not transaction.onvopaycard_txnid:
                                                    transaction.write({
                                                            'onvopaycard_txnid': confirmar_intencion.get('id'),
                                                            'onvopaycard_txcurrency': self.currency_id.name,
                                                        })
                                                
                                                transaction._set_error("Pago declinado")
                                                
                                                if enviar_mensaje_reintento:
                                                    template_enviar_reintento.send_mail(transaction.id, force_send=True)
                                                    #_logger.debug("______correo reintento______:enviado")
                                                
                                            elif status_status == 'failed':
                                                if not transaction.onvopaycard_txnid:
                                                    transaction.write({
                                                            'onvopaycard_txnid': confirmar_intencion.get('id'),
                                                            'onvopaycard_txcurrency': self.currency_id.name,
                                                        })
                                                if enviar_mensaje_reintento:
                                                    transaction._set_error("Pago declinado")
                                                    template_enviar_reintento.send_mail(transaction.id, force_send=True)
                                                    #_logger.debug("______correo reintento______:enviado")
                                                
                                            else:
                                                
                                                transaction._set_error("No identificado!")
                                                #_logger.debug("______error no identificado______")

                                        
                                        elif confirmar_intencion.get('status') == "succeeded":
                                            #_logger.debug("_______confirmar_intencion______:succeeded")
                                            key = token.provider_id.onvopaycard_secret_key
                                            result = onvopay.ApiOnvopayCard._consultar_intencion_pago(key,confirmar_intencion.get('id'))
                                            
                                            balanceTransaction = result.get('balanceTransaction')
                                            if balanceTransaction:
                                                fee =  balanceTransaction['fee']
                                                fees = fee / 100
                                            
                                            transaction.write({
                                                    'onvopaycard_txnid': result.get('id'),
                                                    'onvopaycard_txcurrency': factura.currency_id.name,
                                                    'provider_reference': result.get('id'),
                                                    # 'fees': fees
                                                })
                                            
                                            transaction._set_done()
                                            transaction._finalize_post_processing()
                                            
                                            
                                        
                                        elif confirmar_intencion.get('status') == "pending":
                                            transaction.write({
                                                    'onvopaycard_txnid': result.get('id'),
                                                    'onvopaycard_txcurrency': self.currency_id.name,
                                                })
                                            
                                            transaction._set_pending()

                                        elif confirmar_intencion.get('statusCode') == "404":
                                            error = result.get('message')
                                            transaction.write({
                                                'provider_reference': result.get('id'),
                                            })
                                            
                                            transaction._set_error(error)
                                            
                                        else:
                                            error = result.get('status')
                                            transaction.write({
                                                'provider_reference': result.get('id'),
                                            })
                                            
                                            transaction._set_error(error)
                                    
                                    elif crear_intension.get('status') == "canceled":
                                        error = crear_intension.get('status')
                                        transaction.write({
                                            'provider_reference': crear_intension.get('id'),
                                        })
                                        
                                        transaction._set_error(error)
                                        
                                        if enviar_mensaje_reintento:
                                            template_enviar_reintento.send_mail(transaction.id, force_send=True)
                                            #_logger.debug("______correo reintento______:enviado")
                                        
                                    elif crear_intension.get('status') == "succeeded":
                                            key = token.provider_id.onvopaycard_secret_key
                                            result = onvopay.ApiOnvopayCard._consultar_intencion_pago(key,confirmar_intencion.get('id'))
                                            #_logger.debug("_______crear_intension______:succeeded")
                                            balanceTransaction = result.get('balanceTransaction')
                                            if balanceTransaction:
                                                fee =  balanceTransaction['fee']
                                                fees = fee / 100
                                            
                                            transaction.write({
                                                    'onvopaycard_txnid': result.get('id'),
                                                    'onvopaycard_txcurrency': factura.currency_id.name,
                                                    'provider_reference': result.get('id'),
                                                    # 'fees': fees
                                                })
                                            
                                            transaction._set_done()
                                            transaction._finalize_post_processing()
                                            
                                    
                                    else:
                                        error = crear_intension.get('status')
                                        transaction.write({
                                            'provider_reference': crear_intension.get('id'),
                                        })
                                        
                                        transaction._set_error(error)

                                else:
                                    _logger.debug('Intentos:...%s / %s ', intento, auto_pay_retries)
                                    
                                    if enviar_mensaje_fallido:
                                        template_enviar_fallido.send_mail(self.id, force_send=True)
                                        #_logger.debug("______correo fallido______:enviado")
                            else:
                                _logger.info('Intentos máximos alcanzados:...%s / %s ', intento, auto_pay_retries)
                        else:
                            _logger.info('Error status: %s', token_status['status'])
    
    @api.model
    def cron_cargosautomaticos(self):
        """ Retry automatic payments for appropriate invoices. """
        tipo = 'out_invoice'
        
        facturas = self.env['account.move'].search([
            ('move_type', '=', tipo),
            ('state', 'in', ['posted']),
            ('amount_residual', '>', 0),
            #('state_tributacion', 'in', ['aceptado'])  #Descomentar para hacer cagos solo de facturas aceptadas en Hacienda
            ], order='id asc')

        for factura in facturas:
            factura.cargo_automatico()
    
    #Validación de método de pago (HACIENDA)                        
    @api.model_create_multi
    def create(self, vals_list):
        
        for vals in vals_list:
            
            partner_id = vals.get('partner_id')
            
            
            partner = partner_id and self.env['res.partner'].browse(partner_id)
            if not vals.get('payment_methods_id') and partner and partner.payment_methods_id:
                vals['payment_methods_id'] = partner.payment_methods_id.id
            elif not vals.get('payment_methods_id'):
                vals['payment_methods_id'] = 2
        
        return super().create(vals_list)