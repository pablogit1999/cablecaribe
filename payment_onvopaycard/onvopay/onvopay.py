# -*- coding: utf-8 -*-
# Desarrollado por FacturaOdooCR.com
import json
import requests

class ApiOnvopayCard():

    """ONVOPAY.com Gateway API integration.
    This class allows contacting the ONVOPAY.com API
    """
    def _crear_cliente(key, partner_id, name, description, email, phone, city,country, line1,line2, postalCode, state):
        headers = {
            'Content-Type': 'application/json',
            'Authorization': 'Bearer %s' % key,
        }
        data = {
            'name': str(name),
            'description': str(description),
            'email': str(email) or '',
            'phone': str(phone) or '',
            'address': {
                'city': str(city) or '',
                'country': str(country) or 'CR',
                'line1': str(line1) or '',
                'line2': str(line2) or '',
                'postalCode': str(postalCode) or '',
                'state': str(state) or ''
            }
        }
        cliente = requests.post('http://api.onvopay.com/v1/customers', headers=headers, data=json.dumps(data))
        return json.loads(cliente._content.decode('utf-8'))
    
    def _crear_metodo_pago_card(key, customerId, number, expMonth, expYear, cvv, holderName):
        headers = {
                'Content-Type': 'application/json',
                'Authorization': 'Bearer %s' % key,
            }
        
        if customerId != '':
            data = {
                'customerId': customerId,
                'type': 'card',
                'card': {
                    'number': number,
                    'expMonth': int(expMonth),
                    'expYear': int(expYear) + 2000,
                    'cvv': cvv,
                    'holderName': holderName,
                },
            }
        else:
            data = {
                'type': 'card',
                'card': {
                    'number': number,
                    'expMonth': int(expMonth),
                    'expYear': int(expYear) + 2000,
                    'cvv': cvv,
                    'holderName': holderName,
                },
            }
        cliente = requests.post('https://api.onvopay.com/v1/payment-methods', headers=headers, data=json.dumps(data))
        return json.loads(cliente._content.decode('utf-8'))

    def _consultar_metodo_pago_card(key, id):
        """
        Consultar intención de pago
        """
        headers = {
                'Content-Type': 'application/json',
                'Authorization': 'Bearer %s' % key,
        }
        metodo = requests.get('https://api.onvopay.com/v1/payment-methods/' + str(id), headers=headers)
        return json.loads(metodo._content.decode('utf-8'))
    
    
    def _crear_metodo_pago_sinpe_movil(key, customerId, number, identification):
        headers = {
            'Content-Type': 'application/json',
            'Authorization': 'Bearer %s' % key,
        }
        
        #FIX IDENTIFICATION
        #0: 0#-####-#### (Ej: 01-1393-1919) Persona física nacional.
        #1: 1########### (Ej: 1293817461127) Persona física residente.
        #2: 2-###-###### (Ej: 2-100-000001) Entidad estatal.
        #3: 3-###-###### (Ej: 3-101-212393) Persona jurídica.
        #4: 4-000-###### (Ej: 4-000-042141) Institución autónoma.
        #5: 5########### (Ej: 5123456789011) Diplomático.
        #9: 1########### (Ej: 1293817461127)""" Extranjero
        size = len(identification)        
        if size == 9:
            identificationType = '0'
        
        elif size == 10 and identification[0] == 2:
            identificationType = '2'
            
        elif size == 10 and identification[0] == 3:
            identificationType = '3'   
        
        elif size == 10 and identification[0] == 4:
            identificationType = '4'          
            
        elif size == 13 and identification[0] == 5:
            identificationType = '5'
        
        elif size == 13 and identification[0] == 1:
            identificationType = '2' 
        else:
            identificationType = '9'
        
        identificacion = list(identification)
        identificacion_tmp = '' 


        if identificationType == '0':
            identificacion_tmp = '0' + identificacion[0] + \
                                 '-' + identificacion[1] + identificacion[2] + identificacion[3] + identificacion[4] + \
                                 '-' + identificacion[5] + identificacion[6] + identificacion[7] + identificacion[8]

        if identificationType == '2' or identificationType == '3' or identificationType == '4' :
            identificacion_tmp = identificacion[0] + \
                                 '-' + identificacion[1] +identificacion[2] +identificacion[3] + \
                                 '-' + identificacion[4] + identificacion[5] + identificacion[6] + \
                                 + identificacion[7] + identificacion[8] + identificacion[9]

        if identificationType == '1' or identificationType == '5' or identificationType == '9':
            identificacion_tmp = identificacion[0] +identificacion[1] +identificacion[2] + identificacion[3] + \
                                 identificacion[4] + identificacion[5] + identificacion[6] + identificacion[7] + \
                                 identificacion[8] + identificacion[9] + identificacion[10] + identificacion[11] + identificacion[12]
        
        
        if customerId != '':
            data = {
                'customerId': customerId,
                'type': 'mobile_number',
                'mobileNumber': {
                    'number': number,
                    'identification': identificacion_tmp,
                    'identificationType': int(identificationType),
                }
            }
        else:
            data = {
                'type': 'mobile_number',
                'mobileNumber': {
                    'number': '+506' + number,
                    'identification': identificacion_tmp,
                    'identificationType': int(identificationType),
                }
            }
        cliente = requests.post('http://api.onvopay.com/v1/payment-methods', headers=headers, data=json.dumps(data))
        return json.loads(cliente._content.decode('utf-8'))      

    # Crear un Método de pago SINPE IBAN
    def _crear_metodo_pago_sinpe(key, customerId, IBAN, identification):
        headers = {
            'Content-Type': 'application/json',
            'Authorization': 'Bearer %s' % key,
        }
        #FIX IDENTIFICATION
        #0: 0#-####-#### (Ej: 01-1393-1919) Persona física nacional.
        #1: 1########### (Ej: 1293817461127) Persona física residente.
        #2: 2-###-###### (Ej: 2-100-000001) Entidad estatal.
        #3: 3-###-###### (Ej: 3-101-212393) Persona jurídica.
        #4: 4-000-###### (Ej: 4-000-042141) Institución autónoma.
        #5: 5########### (Ej: 5123456789011) Diplomático.
        #9: 1########### (Ej: 1293817461127)""" Extranjero
        size = len(identification)
        if size == 9:
            identificationType = '0'
        
        elif size == 10 and identification[0] == 2:
            identificationType = '2'
            
        elif size == 10 and identification[0] == 3:
            identificationType = '3'   
        
        elif size == 10 and identification[0] == 4:
            identificationType = '4'          
            
        elif size == 13 and identification[0] == 5:
            identificationType = '5'
        
        elif size == 13 and identification[0] == 1:
            identificationType = '2' 
        else:
            identificationType = '9'
        
        identificacion = list(identification)
        identificacion_tmp = ''       
        
        if identificationType == '0':
            identificacion_tmp = '0' + identificacion[0] + \
                                 '-' + identificacion[1] + identificacion[2] + identificacion[3] + identificacion[4] + \
                                 '-' + identificacion[5] + identificacion[6] + identificacion[7] + identificacion[8]

        if identificationType == '2' or identificationType == '3' or identificationType == '4' :
            identificacion_tmp = identificacion[0] + \
                                 '-' + identificacion[1] +identificacion[2] +identificacion[3] + \
                                 '-' + identificacion[4] + identificacion[5] + identificacion[6] + \
                                 + identificacion[7] + identificacion[8] + identificacion[9]

        if identificationType == '1' or identificationType == '5' or identificationType == '9':
            identificacion_tmp = identificacion[0] +identificacion[1] +identificacion[2] + identificacion[3] + \
                                 identificacion[4] + identificacion[5] + identificacion[6] + identificacion[7] + \
                                 identificacion[8] + identificacion[9] + identificacion[10] + identificacion[11] + identificacion[12]
        
        if customerId != '':
            data = {
                'customerId': customerId,
                'type': 'bank_account',
                'bankAccount': {
                    'IBAN': IBAN,
                    'identification': identificacion_tmp,
                    'identificationType': int(identificationType),
                }
            }
        else:
            data = {
                'type': 'bank_account',
                'bankAccount': {
                    'IBAN': IBAN,
                    'identification': identificacion_tmp,
                    'identificationType': int(identificationType),
                }
            }            
        cliente = requests.post('http://api.onvopay.com/v1/payment-methods', headers=headers, data=json.dumps(data))
        return json.loads(cliente._content.decode('utf-8'))

    def _crear_intencion_pago(key, amount, currency, description):
        """
        Crear intención de pago para cliente
        """
        headers = {
            'Content-Type': 'application/json',
            'Authorization': 'Bearer %s' % key,
        }
        amount_int = int(round(amount * 100))
        data = {
            'amount': amount_int,
            'currency': str(currency),
            'description': str(description)
        }
        intencion = requests.post('https://api.onvopay.com/v1/payment-intents', headers=headers, data=json.dumps(data))
        return json.loads(intencion._content.decode('utf-8'))

    def _confirmar_intencion_pago(key, id, paymentMethodId):
        """
        Confirmar intención de pago
        """
        headers = {
            'Content-Type': 'application/json',
            'Authorization': 'Bearer %s' % key,
        }
        data = {
            'paymentMethodId': paymentMethodId,
        }
        intencion = requests.post('https://api.onvopay.com/v1/payment-intents/' + id + '/confirm', headers=headers, data=json.dumps(data))
        return json.loads(intencion._content.decode('utf-8'))

    def _consultar_intencion_pago(key, id):
        """
        Consultar intención de pago
        """
        headers = {
                'Content-Type': 'application/json',
                'Authorization': 'Bearer %s' % key,
        }
        intencion = requests.get('https://api.onvopay.com/v1/payment-intents/' + str(id), headers=headers)
        return json.loads(intencion._content.decode('utf-8'))

    def _verificar_intencion_pago(key, id, amount):
        """
        Verificar intención de pago
        """
        headers = {
                'Content-Type': 'application/json',
                'Authorization': 'Bearer %s' % key,
        }
        intencion = requests.get('https://api.onvopay.com/v1/payment-intents/' + str(id), headers=headers)
        return json.loads(intencion._content.decode('utf-8'))
    