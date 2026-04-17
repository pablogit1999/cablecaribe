import datetime
import logging

from odoo import api, fields
from odoo.api import Environment

_logger = logging.getLogger(__name__)


class InvoiceImpl:
    _message = ''

    def _log(self, env, endpoint, headers, params, response, partner=None, error=None):
        try:
            detail = str(response)
            if isinstance(response, dict):
                items = [response]
            elif isinstance(response, list):
                items = response if response else [{}]
            else:
                # Respuesta escalar (pagar, reversar, etc.)
                code = str(response)
                exito = code in ('0', '0.0', '')
                vals = {
                    'endpoint': endpoint,
                    'fecha_hora': datetime.datetime.now(),
                    'usuario_gti': headers.get('Usuario', ''),
                    'id_deudor': params.get('IdDeudor', ''),
                    'factura': params.get('Factura', ''),
                    'periodo': params.get('Periodo', ''),
                    'cliente_cod': str(params.get('Cliente', '')),
                    'contrato': str(params.get('Contrato', '')),
                    'tipo_busqueda': str(params.get('TipoBusqueda', '') or ''),
                    'monto': params.get('Monto', 0.0) or 0.0,
                    'banco': str(params.get('Banco', '') or ''),
                    'agencia': str(params.get('Agencia', '') or ''),
                    'nota_credito': params.get('NotaCredito', 0.0) or 0.0,
                    'codigo_respuesta': code,
                    'exito': exito,
                    'detalle_respuesta': detail,
                    'error_msg': str(error) if error else '',
                }
                if partner:
                    vals['partner_id'] = partner.id
                env['gti.api.log'].sudo().create(vals)
                return
            for item in items:
                code = str(item.get('CODIGO', '')) if item else '0'
                exito = code in ('0', '0.0', '')
                factura = params.get('Factura', '')
                periodo = params.get('Periodo', '')
                id_deudor = params.get('IdDeudor', '')
                cliente_cod = str(params.get('Cliente', ''))
                contrato = str(params.get('Contrato', ''))
                item_partner = partner
                if item and exito:
                    factura = factura or item.get('FACTURA', '')
                    periodo = periodo or item.get('PERIODO', '')
                    vat = item.get('IDDEUDOR', '') or params.get('IdDeudor', '')
                    quote = env['subscription.installment'].sudo().search(
                        [('name', '=', item.get('FACTURA', '')),
                         ('contract_number', '=', vat)], limit=1)
                    if quote:
                        if not item_partner:
                            item_partner = quote.partner_id or None
                    else:
                        nombre = item.get('NOMBRE', '')
                        if nombre and not item_partner:
                            item_partner = env['res.partner'].sudo().search(
                                [('name', '=', nombre)], limit=1) or None
                vals = {
                    'endpoint': endpoint,
                    'fecha_hora': datetime.datetime.now(),
                    'usuario_gti': headers.get('Usuario', ''),
                    'id_deudor': id_deudor,
                    'factura': factura,
                    'periodo': periodo,
                    'cliente_cod': cliente_cod,
                    'contrato': contrato,
                    'tipo_busqueda': str(params.get('TipoBusqueda', '') or ''),
                    'monto': params.get('Monto', 0.0) or 0.0,
                    'banco': str(params.get('Banco', '') or ''),
                    'agencia': str(params.get('Agencia', '') or ''),
                    'nota_credito': params.get('NotaCredito', 0.0) or 0.0,
                    'codigo_respuesta': code,
                    'exito': exito,
                    'detalle_respuesta': detail,
                    'error_msg': str(error) if error else '',
                }
                if item_partner:
                    vals['partner_id'] = item_partner.id
                env['gti.api.log'].sudo().create(vals)
        except Exception as log_err:
            _logger.warning("GtiApiLog: no se pudo registrar el log: %s", log_err, exc_info=True)

    def consulta_factura(self, headers, params, env: Environment):
        response_data = []
        if self.auth(env, headers.get('Usuario'), headers.get('Clave')):
            try:
                code, vat = self.get_params_consultar(params)
                if code == 0:
                    # client_id = env['res.partner'].sudo().search([('vat', '=', vat)])
                    # if client_id:
                    # sale_order_ids= env['sale.order'].sudo().search([('partner_id', '=', client_id.id)])
                    # for sale_order in sale_order_ids:
                    quote_ids = env['subscription.installment'].sudo().search(
                        [('contract_number', '=', vat),
                         ('state', 'in', ['pending', 'mora']),('is_overdue_fee', '=', False),
                         ('start', '<=', fields.Date.today())], order='end asc')
                    if quote_ids:
                        for quote in quote_ids:
                            moras = env['subscription.installment'].sudo().search(
                                [('contract_number', '=', vat),
                                 ('state', 'in', ['pending', 'mora']), ('is_overdue_fee', '=', True),
                                 ('start', '<=', fields.Date.today()),
                                 ('original_installment_id','=', quote.id)],
                                order='end asc')
                            amount = int(round(quote.amount_total, 2))
                            for mora in moras:
                                amount += int(round(mora.amount_total, 2))
                            period = self.get_period(quote)
                            response_data.append({
                                "CODIGO": 0,
                                "MONTO": float(round(amount, 2)),
                                "FACTURA": quote.name,
                                "PERIODO": period,
                                "NOMBRE": quote.subscription_id.partner_id.name,
                                "VENCIMIENTO": quote.due.strftime("%d/%m/%Y"),
                                "IDDEUDOR": vat
                            })
                    else:
                        response_data.append({
                            "CODIGO": 3,
                            "MONTO": 0.00,
                            "FACTURA": '',
                            "PERIODO": '',
                            "NOMBRE": '',
                            "VENCIMIENTO": '',
                            "IDDEUDOR": vat
                        })
                    # else:
                    #     response_data = {
                    #         "CODIGO": 2,
                    #         "MONTO": 0.00,
                    #         "FACTURA": '',
                    #         "PERIODO": '',
                    #         "NOMBRE": '',
                    #         "VENCIMIENTO": '',
                    #         "IDDEUDOR": vat
                    #     }
                else:
                    response_data.append({
                        "CODIGO": code,
                        "MONTO": 0.00,
                        "FACTURA": '',
                        "PERIODO": '',
                        "NOMBRE": '',
                        "VENCIMIENTO": '',
                        "IDDEUDOR": vat
                    })
            except Exception as e:
                response_data.append({
                    "CODIGO": 3,
                    "MONTO": 0.00,
                    "FACTURA": '',
                    "PERIODO": '',
                    "NOMBRE": '',
                    "VENCIMIENTO": '',
                    "IDDEUDOR": ''
                })
                "invalid user {}".format(e)
                return response_data

        else:
            response_data.append({
                "CODIGO": 4,
                "MONTO": 0,
                "FACTURA": '',
                "PERIODO": '',
                "NOMBRE": '',
                "VENCIMIENTO": '',
                "IDDEUDOR": ''
            })
        self._log(env, 'consulta_factura', headers, params, response_data)  # <- AQUÍ
        return response_data

    def consulta_nombre(self, headers, params, env: Environment):
        response_data = ''
        if self.auth(env, headers.get('Usuario'), headers.get('Clave')):
            try:
                code = 0
                client = params.get('Cliente')
                if not isinstance(client, int) or len(str(client)) > 3:
                    code = 5
                # IdDeudor	Identificador del Deudor.	30	String
                vat = (params.get('IdDeudor') or '')[-7:].zfill(7)
                if not isinstance(params.get('IdDeudor'), str) or len(vat) > 30:
                    code = 5
                # Factura	Identificador de la factura que se desea consultar.	20	String
                invoice = (params.get('Factura') or '').lstrip('0')
                if not isinstance(params.get('Factura'), str) or len(invoice) > 20:
                    code = 5
                if code == 0:
                    quotes = env['subscription.installment'].sudo().search(
                        [('name', '=', invoice), ('start', '<=', fields.Date.today()),
                         ('contract_number', '=', vat)], limit=1)
                    if len(quotes) == 1:
                        response_data = quotes.subscription_id.partner_id.name
            except Exception as e:
                response_data = ''
                "invalid user {}".format(e)
                return response_data
        else:
            response_data = '4'
        self._log(env, 'consulta_nombre', headers, params, {'CODIGO': 0, 'NOMBRE': response_data} if response_data and response_data != '4' else response_data or '0')
        return response_data

    def consulta_rubros(self, headers, params, env: Environment):
        response_data = []
        if self.auth(env, headers.get('Usuario'), headers.get('Clave')):
            try:
                code, invoice, vat = self.get_params_rubros(params)
                if code == 0:
                    quotes = env['subscription.installment'].sudo().search(
                        [('name', '=', invoice), ('start', '<=' ,fields.Date.today()),
                         ('state', 'in', ['mora', 'pending']), ('contract_number', '=', vat)], limit=1)

                    if quotes:
                        codigo_rubro = 1
                        for quote in quotes:
                            moras = env['subscription.installment'].sudo().search(
                                [('contract_number', '=', vat),
                                 ('state', 'in', ['pending', 'mora']), ('is_overdue_fee', '=', True),
                                 ('start', '<=', fields.Date.today()),
                                 ('original_installment_id', '=', quote.id)],
                                order='end asc')
                            amount = int(round(quote.amount_total, 2))
                            for mora in moras:
                                amount += int(round(mora.amount_total, 2))
                            response_data.append({
                                "CODIGO": 0,
                                "CODIGORUBRO": codigo_rubro,
                                "VALOR": float(round(amount,2)),
                            })

                    else:
                        response_data.append({
                            "CODIGO": 3,
                            "CODIGORUBRO": 1,
                            "VALOR": '0'
                        })
                else:
                    response_data.append({
                        "CODIGO": code,
                        "CODIGORUBRO": 1,
                        "VALOR": '0'
                    })
            except Exception as e:
                response_data.append({
                    "CODIGO": 1,
                    "CODIGORUBRO": 1,
                    "VALOR": '0'
                })
                _logger.info("Error del sistema al ejecutar el proceso {}".format(e))
                return response_data
        else:
            response_data.append({
                "CODIGO": 4,
                "CODIGORUBRO": 1,
                "VALOR": '0'
            })
        self._log(env, 'consulta_rubros', headers, params, response_data)  # <- AQUÍ
        return response_data

    def pagar(self, headers, params, env: Environment):
        response_data = 1
        if self.auth(env, headers.get('Usuario'), headers.get('Clave')):
            try:
                amount, bank, branch, invoice, note, response_data, vat = self.get_params_pagar(params, response_data)
                if response_data != 5:
                    quotes = env['subscription.installment'].sudo().search(
                        [('name', '=', invoice), ('start', '<=', fields.Date.today()),
                         ('state', 'in', ['mora', 'pending']), ('contract_number', '=', vat)], limit=1)
                    installments = quotes

                    if quotes:
                        if quotes and not quotes._check_is_oldest_unpaid():
                            return 7 # cuando el cliente no seleccion la mas antigu
                        for quote in quotes:
                            quote_amount = quote.amount_total
                            moras = env['subscription.installment'].sudo().search(
                                [('contract_number', '=', vat),
                                 ('state', 'in', ['pending', 'mora']), ('is_overdue_fee', '=', True),
                                 ('start', '<=', fields.Date.today()),
                                 ('original_installment_id', '=', quote.id)],
                                order='end asc')
                            for mora in moras:
                                quote_amount += mora.amount_total
                                installments |= moras
                                mora.payment_value = mora.amount_total
                            quote.payment_value = quote.amount_total
                    if int(amount) == int(round(quote_amount, 2)):
                        journal_id = env['account.journal'].sudo().search([('code', '=', 'GTI')], limit=1)
                        if not journal_id:
                            return 8
                        invoice_id = quotes._create_invoice_from_installments(installments, journal_id.payment_methods_id.id)
                        payment = quotes._create_payment_from_invoice(invoice_id, amount, "GTI")
                        quotes._create_subscription_payment_detail(installments, invoice_id, payment)
                        response_data = 0
                    else:
                        response_data = 8
                    # else:
                    #     response_data = 7
                    # else:
                    #     response_data = 3
                else:
                    response_data = 5
                    _logger.info("Error datos de entrada")
                    return response_data
            except Exception as e:
                response_data = 1
                _logger.info("Error del sistema al ejecutar el proceso {}".format(e))
                return response_data
        else:
            response_data = 4
        self._log(env, 'pagar', headers, params, response_data)  # <- AQUÍ
        return response_data

    def reversar(self, headers, params, env: Environment):
        response_data = 1
        if self.auth(env, headers.get('Usuario'), headers.get('Clave')):
            try:
                bank, branch, invoice, response_data, vat = self.get_params_reversar(params, response_data)
                if response_data != 5:
                    quotes = env['subscription.installment'].sudo().search(
                        [('name', '=', invoice), ('start', '<=', fields.Date.today()),
                         ('state', 'in', ['paid']), ('contract_number', '=', vat)], limit=1)
                    if quotes:
                        quotes.action_credit_note()
                        return 0
                    else:
                        response_data = 3
            except Exception as e:
                response_data = 1
                "invalid user {}".format(e)
                return response_data
        else:
            response_data = 4
        self._log(env, 'reversar', headers, params, response_data)  # <- AQUÍ
        return response_data

    def auth(self, env, login, password):
        user = env['res.users'].sudo().search([
            ('login', '=', login)], limit=1)
        if not user:
            return False
        else:
            db = env.cr.dbname
            try:
                env['res.users'].sudo().check(db, user.id, password)
                return True
            except Exception as e:
                self._message = "invalid user {}".format(e)
                return False

    @api.model
    def get_params_pagar(self, params, response_data):
        client = params.get('Cliente')
        if not isinstance(client, int) or len(str(client)) > 3:
            response_data = 5
        # Contrato	Código del contrato asignado por el banco.	3	Int
        contract = params.get('Contrato')
        if not isinstance(contract, int) or len(str(contract)) > 3:
            response_data = 5
        # IdDeudor	Identificador del Deudor	30	String
        vat = params.get('IdDeudor')
        if not isinstance(vat, str) or len(vat) > 30:
            response_data = 5
        # Factura	Identificador de la factura que se desea pagar	20	String
        invoice = (params.get('Factura') or '').lstrip('0')
        # invoice = invoice.rjust(20, '0')
        if not isinstance(params.get('Factura'), str) or len(invoice) > 20:
            response_data = 5
        # Periodo	de la factura que se desea pagar.	8	String
        period = params.get('Periodo')
        if not isinstance(period, str) or len(period) > 8:
            response_data = 5
        # Monto	Es el monto total de las facturas a pagar.	18	Decimal (16, 2)
        amount = params.get('Monto')
        if not isinstance(amount, float) or len(str(amount)) > 19:
            response_data = 5
        # Banco	Código de banco donde se realizó el pago.	5	String
        bank = params.get('Banco')
        if not isinstance(bank, str) or len(bank) > 5:
            response_data = 5
        # Agencia	del banco donde se realizó el pago.	6	String
        branch = params.get('Agencia')
        if not isinstance(branch, str) or len(branch) > 6:
            response_data = 5
        # NotaCredito	Es la nota de crédito 	20	Decimal (18, 2)
        note = params.get('NotaCredito')
        if not isinstance(note, float) or len(str(note)) > 21:
            response_data = 5
        return amount, bank, branch, invoice, note, response_data, vat

    @api.model
    def get_params_reversar(self, params, response_data):
        client = params.get('Cliente')
        if not isinstance(client, int) or len(str(client)) > 3:
            response_data = 5
        # Contrato	Código del contrato asignado por el banco.	3	Int
        contract = params.get('Contrato')
        if not isinstance(contract, int) or len(str(contract)) > 3:
            response_data = 5
        # IdDeudor	Identificador del Deudor	30	String
        vat = params.get('IdDeudor')
        if not isinstance(vat, str) or len(vat) > 30:
            response_data = 5
        # Factura	Identificador de la factura que se desea pagar	20	String
        invoice = (params.get('Factura') or '').lstrip('0')
        if not isinstance(params.get('Factura'), str) or len(invoice) > 20:
            response_data = 5
        # Periodo	de la factura que se desea pagar.	8	String
        period = params.get('Periodo')
        if not isinstance(period, str) or len(period) > 8:
            response_data = 5
        # Banco	Código de banco donde se realizó el pago.	5	String
        bank = params.get('Banco')
        if not isinstance(bank, str) or len(bank) > 5:
            response_data = 5
        # Agencia	del banco donde se realizó el pago.	6	String
        branch = params.get('Agencia')
        if not isinstance(branch, str) or len(branch) > 6:
            response_data = 5
        return bank, branch, invoice, response_data, vat

    @api.model
    def get_period(self, quote):
        period = '00%s%s' % (quote.start.year, str(quote.start.month).zfill(2))
        return period

    @api.model
    def get_params_rubros(self, params):
        code = 0
        # Cliente	Código de cliente asignado por el banco.	3	Int
        client = params.get('Cliente')
        if not isinstance(client, int) or len(str(client)) > 3:
            code = 5
        # Contrato	Código del contrato asignado por el banco.	3	Int
        contract = params.get('Contrato')
        if not isinstance(contract, int) or len(str(contract)) > 3:
            code = 5
        # IdDeudor	Identificador del deudor.	30	String
        vat = params.get('IdDeudor')
        if not isinstance(vat, str) or len(vat) > 30:
            code = 5
        # Factura	Identificador de la factura que se desea consultar.	20	String
        invoice = (params.get('Factura') or '').lstrip('0')
        # invoice = invoice.rjust(20, '0')
        if not isinstance(params.get('Factura'), str) or len(invoice) > 20:
            code = 5
        # Periodo	de la factura que se desea consultar.	8	String
        period = params.get('Periodo')
        if not isinstance(period, str) or len(period) > 8:
            code = 5
        return code, invoice, vat

    @api.model
    def get_params_consultar(self, params):
        code = 0
        # Cliente	Código de cliente asignado por el banco.	3	Int
        client = params.get('Cliente')
        if not isinstance(client, int) or len(str(client)) > 3:
            code = 5
        # Contrato	Código del contrato asignado por el banco.	3	Int
        contract = params.get('Contrato')
        if not isinstance(contract, int) or len(str(contract)) > 3:
            code = 5
        # IdDeudor	Identificador del Deudor.	30	String
        vat = (params.get('IdDeudor') or '')[-7:].zfill(7)
        if not isinstance(params.get('IdDeudor'), str) or len(vat) > 30:
            code = 5
        # TipoBúsqueda	Tipo de búsqueda del deudor, 0 por cedula, 1 por servicio.	1	String
        type_search = params.get('TipoBusqueda')
        if not isinstance(type_search, str) or len(type_search) > 1:
            code = 5
        else:
            if type_search not in ['0', '1']:
                code = 5
        return code, vat