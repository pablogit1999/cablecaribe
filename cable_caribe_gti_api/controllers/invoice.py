import datetime
import logging

from odoo import api, fields
from odoo.api import Environment

_logger = logging.getLogger(__name__)


class InvoiceImpl:
    _message = ''

    def consulta_factura(self, headers, params, env: Environment):
        if self.auth(env, headers.get('Usuario'), headers.get('Clave')):
            try:
                code, vat = self.get_params_consultar(params)
                if code == 0:
                    response_data = []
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
                                "MONTO": amount,
                                "FACTURA": quote.name,
                                "PERIODO": period,
                                "NOMBRE": quote.partner_id.name,
                                "VENCIMIENTO": quote.end.strftime("%d/%m/%Y"),
                                "IDDEUDOR": quote.partner_id.vat
                            })
                    else:
                        response_data = {
                            "CODIGO": 3,
                            "MONTO": 0.00,
                            "FACTURA": '',
                            "PERIODO": '',
                            "NOMBRE": '',
                            "VENCIMIENTO": '',
                            "IDDEUDOR": vat
                        }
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
                    response_data = {
                        "CODIGO": code,
                        "MONTO": 0.00,
                        "FACTURA": '',
                        "PERIODO": '',
                        "NOMBRE": '',
                        "VENCIMIENTO": '',
                        "IDDEUDOR": vat
                    }
            except Exception as e:
                response_data = {
                    "CODIGO": 3,
                    "MONTO": 0.00,
                    "FACTURA": '',
                    "PERIODO": '',
                    "NOMBRE": '',
                    "VENCIMIENTO": '',
                    "IDDEUDOR": ''
                }
                "invalid user {}".format(e)
                return response_data
        else:
            response_data = {
                "CODIGO": 4,
                "MONTO": 0,
                "FACTURA": '',
                "PERIODO": '',
                "NOMBRE": '',
                "VENCIMIENTO": '',
                "IDDEUDOR": ''
            }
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
                vat = params.get('IdDeudor')
                if not isinstance(vat, str) or len(vat) > 30:
                    code = 5
                # Factura	Identificador de la factura que se desea consultar.	20	String
                invoice = params.get('Factura')
                invoice = invoice.rjust(20, '0')
                if not isinstance(invoice, str) or len(invoice) > 20:
                    code = 5
                if code == 0:
                    client_id = env['res.partner'].sudo().search([('vat', '=', vat)])
                    quote_ids = env['subscription.installment'].sudo().search(
                        [('partner_id', '=', client_id.id), ('name', '=', invoice)])
                    if len(quote_ids) == 1:
                        response_data = client_id.name
            except Exception as e:
                response_data = ''
                "invalid user {}".format(e)
                return response_data
        else:
            response_data = '4'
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
                            for mora in moras:
                                response_data.append({
                                    "CODIGO": 0,
                                    "CODIGORUBRO": codigo_rubro,
                                    "VALOR": mora.amount_total,
                                })
                                codigo_rubro += 1
                            response_data.append({
                                "CODIGO": 0,
                                "CODIGORUBRO": codigo_rubro,
                                "VALOR": quote.amount_total,
                            })

                    else:
                        response_data = {
                            "CODIGO": 3,
                            "CODIGORUBRO": 1,
                            "VALOR": '0'
                        }
                else:
                    response_data = {
                        "CODIGO": code,
                        "CODIGORUBRO": 1,
                        "VALOR": '0'
                    }
            except Exception as e:
                response_data = {
                    "CODIGO": 1,
                    "CODIGORUBRO": 1,
                    "VALOR": '0'
                }
                _logger.info("Error del sistema al ejecutar el proceso {}".format(e))
                return response_data
        else:
            response_data = {
                "CODIGO": 4,
                "CODIGORUBRO": 1,
                "VALOR": '0'
            }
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
                        invoice_id = quotes._create_invoice_from_installments(installments)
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
        return response_data

    def reversar(self, headers, params, env: Environment):
        response_data = 1
        if self.auth(env, headers.get('Usuario'), headers.get('Clave')):
            try:
                bank, branch, invoice, response_data, vat = self.get_params_reversar(params, response_data)
                if response_data != 5:
                    client_id = env['res.partner'].sudo().search([('vat', '=', vat)])
                    quote_id = env['subscription.installment'].sudo().search(
                        [('partner_id', '=', client_id.id), ('name', '=', invoice)])
                    if quote_id:
                        invoice_payments = quote_id.invoice_id.invoice_payments_widget['content']
                        for invoice_payment in invoice_payments:
                            payment_id = invoice_payment['account_payment_id']
                            account_payment = env['account.payment'].sudo().search([('id', '=', payment_id)])
                            account_payment.action_draft()
                            account_payment.action_cancel()
                            response_data = 0
                            quote_id.state='pending'
                    else:
                        response_data = 3
            except Exception as e:
                response_data = 1
                "invalid user {}".format(e)
                return response_data
        else:
            response_data = 4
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
        invoice = params.get('Factura')
        # invoice = invoice.rjust(20, '0')
        if not isinstance(invoice, str) or len(invoice) > 20:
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
        invoice = params.get('Factura')
        invoice = invoice.rjust(20, '0')
        if not isinstance(invoice, str) or len(invoice) > 20:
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
        period = '00%s%s' % (quote.start.year, str(quote.month_index).zfill(2))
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
        invoice = params.get('Factura')
        # invoice = invoice.rjust(20, '0')
        if not isinstance(invoice, str) or len(invoice) > 20:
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
        vat = params.get('IdDeudor')
        if not isinstance(vat, str) or len(vat) > 30:
            code = 5
        # TipoBúsqueda	Tipo de búsqueda del deudor, 0 por cedula, 1 por servicio.	1	String
        type_search = params.get('TipoBusqueda')
        if not isinstance(type_search, str) or len(type_search) > 1:
            code = 5
        else:
            if type_search not in ['0', '1']:
                code = 5
        return code, vat
