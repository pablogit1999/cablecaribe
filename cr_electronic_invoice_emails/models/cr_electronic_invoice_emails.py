# -*- coding: utf-8 -*-
import logging
import base64
import re

from odoo import api, fields, models, tools, _
from odoo.exceptions import UserError

from lxml import etree

_logger = logging.getLogger(__name__)


class ElectronicInvoiceEmails(models.Model):
    _name = 'cr_electronic_invoice_emails'
    _description = 'Importación de facturas de proveedores desde correo electrónico'

    name = fields.Char(string='Factura', required=True)
    company_id = fields.Many2one(
        'res.company', required=True, default=lambda self: self.env.company
    )
    fecha = fields.Char(string='Fecha', required=True)
    email = fields.Char(string='Email', required=True)
    email_body = fields.Text(string='Correo')
    partner_id = fields.Many2one('res.partner', string='Proveedor')

    currency_id = fields.Many2one('res.currency', string='Moneda')

    invoice_id = fields.Many2one('account.move', string='Factura de Proveedor')

    server_id = fields.Many2one('cr_electronic_invoice_servers', string='Servidor', index=True, default=False)

    pdf_factura = fields.Binary(string="Archivo PDF Factura Tributación",
                                copy=False,
                                attachment=True
                                )
    pdf_factura_nombre = fields.Char(
        string="PDF Factura",
        copy=False
    )
    xml_factura = fields.Binary(string="Archivo XML Factura Tributación",
                                copy=False,
                                attachment=True
                                )
    xml_factura_nombre = fields.Char(
        string="XML Factura",
        copy=False
    )
    xml_respuesta = fields.Binary(string="Archivo XML Respuesta Tributación",
                                  copy=False,
                                  attachment=True
                                  )
    xml_respuesta_nombre = fields.Char(
        string="XML Respuesta",
        copy=False
    )
    estado = fields.Selection(
        selection=[
            ('pendiente', 'Pendiente'),
            ('procesado', 'Procesado'),
            ('ignorar', 'Ignorar'),
            ('error', 'Error')
        ],
        string='Estado email', default='pendiente',
        copy=False
    )
    log = fields.Text(string='Log')
    attachment_ids = fields.Many2many('ir.attachment', string='Attachments')

    def crear_factura(self):
        account = False

        purchase_journal = self.env['account.journal'].search([('type', '=', 'purchase'), ('company_id', '=', self.company_id.id)], limit=1)
        default_account_id = purchase_journal.expense_account_id.id
        if default_account_id:
            account = self.env['account.account'].search([('id', '=', default_account_id)], limit=1)
        else:
            default_account_id = self.env['ir.config_parameter'].sudo().get_param('expense_account_id')
            if default_account_id:
                account = self.env['account.account'].search([('id', '=', default_account_id)], limit=1)


        factura = self.env['account.move']

        _logger.debug('-----CREAR FACTURA PROVEEDOR-------')
        total_impuestos = 0.0

        try:
            invoice_xml = etree.fromstring(base64.b64decode(self.xml_factura))
            namespaces = invoice_xml.nsmap
            inv_xmlns = namespaces.pop(None)
            namespaces['inv'] = inv_xmlns
            nombre = namespaces['inv'].rstrip('/').rsplit('/', 1)[-1]

            if nombre == 'notaCreditoElectronica':
                move_type = "in_refund"
                tipo_documento = "NC"
            else:
                move_type = "in_invoice"
                tipo_documento = "CCE"

            number_electronic = invoice_xml.xpath("inv:Clave", namespaces=namespaces)[0].text
            sequence = invoice_xml.xpath("inv:NumeroConsecutivo", namespaces=namespaces)[0].text

            total = invoice_xml.xpath("inv:ResumenFactura/inv:TotalComprobante", namespaces=namespaces)[0].text
            # total_impuestos = invoice_xml.xpath("inv:ResumenFactura/inv:TotalImpuesto", namespaces=namespaces)[0].text
            total_impuestos = sum(
                float(monto) for monto in invoice_xml.xpath(
                    "inv:ResumenFactura/inv:TotalDesgloseImpuesto/inv:TotalMontoImpuesto/text()",
                    namespaces=namespaces
                )
            )
            moneda = invoice_xml.xpath("inv:ResumenFactura/inv:CodigoTipoMoneda/inv:CodigoMoneda", namespaces=namespaces)[0].text
            currency = self.env['res.currency'].search([('name', '=', moneda)], limit=1)

            condicionventa = invoice_xml.xpath("inv:CondicionVenta", namespaces=namespaces)[0].text
            # mediopago = invoice_xml.xpath("inv:MedioPago", namespaces=namespaces)[0].text
            mediopago = invoice_xml.xpath(
                "inv:ResumenFactura/inv:MedioPago/inv:TipoMedioPago",
                namespaces=namespaces
            )[0].text

        except Exception as e:
            self.log = 'Error crear factura--1--: ' + str(e)
            condicionventa = '01'
            mediopago = self.partner_id.payment_methods_id.id

            invalida = True

        try:
            activity_node = invoice_xml.xpath("inv:CodigoActividad", namespaces=namespaces)
            activity_id = None
            number_electronic = None
            sequence = None
            total = None
            if activity_node:
                activity = self.env['economic.activity'].with_context(active_test=False).search(
                    [('code', '=', activity_node[0].text)], limit=1)
                activity_id = activity.id

            date_issuance = invoice_xml.xpath("inv:FechaEmision", namespaces=namespaces)[0].text
            _logger.debug('date_issuance: %s', date_issuance)
            _logger.debug('activity_id: %s', activity_id)
            _logger.debug('number_electronic:........%s', number_electronic)
            _logger.debug('sequence:........%s', sequence)
            _logger.debug('total:........%s', total)
            _logger.debug('total_impuestos:........%s', total_impuestos)
            # METODO DE PAGO
            if condicionventa == '01':
                invoice_payment_term_id = 1
            else:
                invoice_payment_term_id = 2

            _logger.debug('---mediopago: %s', mediopago)
            if mediopago:
                payment_methods_id = self.env['payment.methods'].search([('sequence', '=', mediopago)], limit=1)

            else:
                payment_methods_id = self.partner_id.payment_methods_id
            _logger.debug('---payment_methods_id: %s', payment_methods_id)
            invalida = False
        except Exception as e:
            self.log = 'Error crear factura:--2--:' + str(e)
            invalida = True
            pass

        # CREAR FACTURA DE PROVEEDOR

        if invalida == False:
            try:
                moneda = \
                invoice_xml.xpath("inv:ResumenFactura/inv:CodigoTipoMoneda/inv:CodigoMoneda", namespaces=namespaces)[
                    0].text
            except Exception:
                moneda = 'CRC'

            _logger.debug('---moneda: %s', moneda)
            currency = self.env['res.currency'].search([('name', '=', moneda)], limit=1)

            vals = {'state': 'draft',
                    'economic_activity_id': activity_id,
                    'date_issuance': date_issuance,
                    'invoice_date': date_issuance,
                    'currency_id': currency.id,
                    'partner_id': self.partner_id.id,
                    'move_type': move_type,
                    'tipo_documento': tipo_documento,
                    'number_electronic': number_electronic,
                    'sequence': sequence,
                    'amount_total_electronic_invoice': total,
                    'amount_tax_electronic_invoice': total_impuestos,
                    'invoice_payment_term_id': invoice_payment_term_id,
                    'payment_methods_id': payment_methods_id.id,
                    'state_invoice_partner': '1',
                    'xml_supplier_approval': self.xml_factura,
                    'company_id': self.company_id.id,
                    }

            factura_creada = factura.create(vals)

            self.invoice_id = factura_creada

            lines = invoice_xml.xpath("inv:DetalleServicio/inv:LineaDetalle", namespaces=namespaces)
            new_lines = []

            cargar = True

            if cargar:
                _logger.debug('****CARGAR XML INFO****')
                factura_creada.with_company(self.company_id).load_xml_data()

            else:
                _logger.debug('---IMPORTAR LÍNEAS DE FACTURA---')
                for line in lines:
                    product_uom_code = line.xpath("inv:UnidadMedida", namespaces=namespaces)[0].text

                    product_uom = self.env['uom.uom'].search([('code', '=', product_uom_code)],
                                                             limit=1).id

                    if product_uom:
                        product_uom_id = product_uom

                    else:
                        product_uom = self.env['uom.uom'].search([('name', '=', 'Unidades')],
                                                                 limit=1).id
                        if product_uom:
                            product_uom_id = product_uom

                        else:
                            product_uom_id = '1'

                    _logger.debug('---UnidadMedida: %s', product_uom_code)
                    _logger.debug('---product_uom: %s', product_uom)

                    total_amount = float(line.xpath("inv:MontoTotal", namespaces=namespaces)[0].text)
                    precio_unitario = float(line.xpath("inv:PrecioUnitario", namespaces=namespaces)[0].text)
                    discount_percentage = 0.0
                    discount_note = None

                    _logger.debug('---total_amount: %s', total_amount)
                    _logger.debug('---precio_unitario: %s', precio_unitario)

                    product = False
                    producto = line.xpath("inv:Detalle", namespaces=namespaces)[0].text
                    cabys_code = line.xpath("inv:Codigo", namespaces=namespaces)[0].text

                    # cabys_product_id = self.env['cabys.producto'].search([('codigo', '=', cabys_code)], limit=1)

                    # VERIFICCIOÓN DE CATEGORÍA DE PRODUCTO

                    # categoria_cabys = cabys_product_id.cabys_categoria1_id.name
                    category_cabys_code = self.env['product.category'].search([('cabys_code', '=', cabys_code)],
                                                                              limit=1)

                    if category_cabys_code:
                        _logger.debug('****CATEGORÍA EXISTE: %s', category_cabys_code.name)

                    else:
                        # _logger.debug('****BUSCAR CATEGORÍA GASTOS: %s', categoria_cabys)
                        category_cabys_code = self.env['product.category'].search([('name', '=', 'GASTOS'),], limit=1)
                    #    valores_categoria = {'name': categoria_cabys,
                    #                 'parent_id': 3,
                    #                 'property_account_expense_categ_id': analytic_account.id}

                    #    category_cabys_code = self.env['product.category'].create(valores_categoria)

                    _logger.debug('****PRODUCTO NOMBRE: %s', producto)

                    product = self.env['product.product'].search([('name', '=', producto),
                                                                  ('active', '=', True),('company_id', '=', self.company_id.id)], limit=1)

                    product_found = ''

                    for prod in product:
                        _logger.debug('****PRODUCTO ENCONTRADO: %s', product)
                        product_found = prod.id

                        _logger.debug('****PRODUCTO ENCONTRADO ID: %s', product_found)

                    if total_amount > 0:
                        discount_node = line.xpath("inv:Descuento", namespaces=namespaces)
                        if discount_node:
                            discount_amount_node = discount_node[0].xpath("inv:MontoDescuento", namespaces=namespaces)[
                                0]
                            discount_amount = float(discount_amount_node.text or '0.0')
                            discount_percentage = discount_amount / total_amount * 100
                            discount_note = discount_node[0].xpath("inv:NaturalezaDescuento", namespaces=namespaces)[
                                0].text
                        else:
                            discount_amount_node = line.xpath("inv:MontoDescuento", namespaces=namespaces)
                            if discount_amount_node:
                                discount_amount = float(discount_amount_node[0].text or '0.0')
                                discount_percentage = discount_amount / total_amount * 100
                                discount_note = line.xpath("inv:NaturalezaDescuento", namespaces=namespaces)[0].text

                    total_tax = 0.0
                    taxes = []
                    tax_nodes = line.xpath("inv:Impuesto", namespaces=namespaces)
                    for tax_node in tax_nodes:
                        tax_code = re.sub(r"[^0-9]+", "", tax_node.xpath("inv:Codigo", namespaces=namespaces)[0].text)
                        tax_amount = float(tax_node.xpath("inv:Tarifa", namespaces=namespaces)[0].text)
                        _logger.debug('------tax_code: %s', tax_code)
                        _logger.debug('------tax_amount: %s', tax_amount)

                        if product and product.non_tax_deductible:
                            tax = self.env['account.tax'].search([('tax_code', '=', tax_code), ('company_id', '=', self.company_id.id)], limit=1)
                        else:
                            tax = self.env['account.tax'].search([('tax_code', '=', tax_code),
                                                                  ('amount', '=', tax_amount),
                                                                  ('type_tax_use', '=', 'purchase'),
                                                                  ('non_tax_deductible', '=', False),
                                                                  ('active', '=', True), ('company_id', '=', self.company_id.id)], limit=1)

                        _logger.debug('------TAX ENCONTRADO: %s', tax)
                        if tax:
                            total_tax += float(tax_node.xpath("inv:Monto", namespaces=namespaces)[0].text)

                            exonerations = tax_node.xpath("inv:Exoneracion", namespaces=namespaces)
                            if exonerations:
                                for exoneration_node in exonerations:
                                    exoneration_percentage = float(exoneration_node.xpath("inv:PorcentajeExoneracion",
                                                                                          namespaces=namespaces)[
                                                                       0].text)
                                    tax = self.env['account.tax'].search([('percentage_exoneration',
                                                                           '=',
                                                                           exoneration_percentage),
                                                                          ('type_tax_use', '=', 'purchase'),
                                                                          ('non_tax_deductible', '=', False),
                                                                          ('has_exoneration', '=', True),
                                                                          ('active', '=', True), ('company_id', '=', self.company_id.id)], limit=1)
                                    taxes.append((4, tax.id))
                            else:
                                taxes.append((4, tax.id))

                        else:
                            if product and product.non_tax_deductible:
                                raise UserError(
                                    _(str('Tax code %s and percentage %s as non-tax ', (tax_code, tax_amount)) +
                                      'deductible is not registered in the system'))
                            raise UserError(_(str('Tax code %s and percentage %s is not ' % (tax_code, tax_amount)) +
                                              'registered in the system'))

                    _logger.debug('------TAXES: %s', taxes)

                    if product:
                        # ACTUALIZAR PRODUCTO
                        product_found = product.id

                        _logger.debug('****product_found: %s', product_found)

                        # for seller in product.seller_ids:
                        #    
                        #    if seller.name.id == self.partner_id.id:
                        #        _logger.debug('****SELLER EXISTE EN PRODUCTO ID: %s', seller.name.id)
                        #        seller.price = precio_unitario

                        #    else:
                        #        seller_id = {'delay': 1.0, 'currency_id': self.currency_id.id, 'min_qty': 1.0, 'price': precio_unitario , 'name': self.partner_id.id}
                        #        _logger.debug('****AGREGAR SELLER EN PRODUCTO seller_id: %s', seller_id)  
                        #    
                        #        supplier_info = self.env['product.supplierinfo'].create(seller_id)
                        #        _logger.debug('****AGREGAR SELLER EN PRODUCTO supplier_info: %s', supplier_info)  

                        #        product.update({'seller_ids': [(6, 0, [supplier_info.id])],
                        #                        'cabys_code': cabys_code,
                        #                        'cabys_product_id': cabys_product_id.id,
                        #                        })

                    else:
                        _logger.debug('****PRODUCTO product_uom_code: %s', product_uom_code)

                        # if product_uom_code == 'Unid' or product_uom_code == 'g' or product_uom_code == 'Oz' or product_uom_code == 'kg':
                        #    detailed_type = 'product'
                        #
                        # elif product_uom_code == 'Sp' or product_uom_code == 'Spe' or product_uom_code == 'St' or product_uom_code == 'Os':
                        #    detailed_type = 'service'
                        #
                        # else:
                        #    detailed_type = 'consu'
                        detailed_type = 'consu'

                        _logger.debug('****PRODUCTO detailed_type: %s', detailed_type)

                        codigocomercial = line.xpath("inv:CodigoComercial", namespaces=namespaces)
                        codigo = ''
                        for cod_comercial in codigocomercial:
                            tipo = cod_comercial.xpath("inv:Tipo", namespaces=namespaces)[0].text

                            if tipo == '04':
                                codigo = cod_comercial.xpath("inv:Codigo", namespaces=namespaces)[0].text
                            if codigo == '' and tipo == '03':
                                codigo = cod_comercial.xpath("inv:Codigo", namespaces=namespaces)[0].text
                            if codigo == '':
                                codigo = ''

                        _logger.debug('****PRODUCTO codigo: %s', codigo)

                        # seller_id = {'name': nombre_emisor,
                        #             'currency_id': invoice.currency_id.id,
                        #             'min_qty': 1,
                        #             'product_uom': product_uom,
                        #             'price': precio_unitario,
                        #             'delay': 7}

                        seller_id = {'delay': 1.0, 'currency_id': self.currency_id.id, 'min_qty': 1.0,
                                     'price': precio_unitario, 'partner_id': self.partner_id.id, 'company_id': self.company_id.id}

                        supplier_info = self.env['product.supplierinfo'].create(seller_id)

                        _logger.debug('****PRODUCTO seller_id: %s', seller_id)

                        nuevo_producto = {'name': producto,
                                          'categ_id': category_cabys_code.id,
                                          'taxes_id': taxes,
                                          'uom_id': product_uom_id,
                                          'uom_po_id': product_uom_id,
                                          'detailed_type': detailed_type,
                                          'cabys_code': cabys_code,
                                          # 'cabys_product_id': cabys_product_id.id,
                                          'default_code': codigo,
                                          'seller_ids': [(6, 0, [supplier_info.id])],
                                          'standard_price': precio_unitario,
                                          'code_type_id': 4,
                                          'company_id': self.company_id.id,}

                        _logger.debug('****PRODUCTO nuevo_producto: %s', nuevo_producto)

                        product = self.env['product.product'].create(nuevo_producto)

                        _logger.debug('****PRODUCTO product: %s', product)

                        for prod in product:
                            product_found = prod.id

                        _logger.debug('****PRODUCTO NUEVO ID: %s', product_found)

                    _logger.debug('-----impuestos de linea: %s', (taxes))
                    sequence = int(line.xpath("inv:NumeroLinea", namespaces=namespaces)[0].text)

                    columns = {'name': line.xpath("inv:Detalle", namespaces=namespaces)[0].text,
                               'currency_id': currency.id,
                               'move_id': factura_creada.id,
                               'price_unit': precio_unitario,
                               'quantity': float(line.xpath("inv:Cantidad", namespaces=namespaces)[0].text),
                               'product_uom_id': product_uom,
                               'sequence': sequence,
                               'discount': float(discount_percentage),
                               'discount_note': discount_note,
                               'product_id': product_found,
                               'account_id': account.id,
                               'economic_activity_id': activity_id,
                               'tax_ids': taxes}

                    _logger.debug('-----columns: %s', (columns))
                    # invoice_line = self.env['account.move.line'].create(columns)
                    existe = 'NO'

                    # VERIFICAR SI LA LÍNEA NO HA SIDO IMPORTADA
                    for inv in factura_creada:
                        lineas = inv.invoice_line_ids
                        for linea in lineas:
                            if linea.sequence == sequence:
                                existe = 'SI'

                    if existe == 'NO':
                        new_lines.append((0, 0, columns))
                    #    invoice_line = self.env['account.move.line'].create(columns)

                _logger.debug('-----new_lines: %s', (new_lines))
                # _logger.debug('-----invoice_line: %s', (invoice_line))
                # newlines = {'invoice_line_ids': new_lines}

                try:
                    self.invoice_id.invoice_line_ids = new_lines
                    self.estado = 'procesado'
                    self.log = 'Importada correctamente'
                except Exception as e:
                    self.estado = 'error'
                    self.log = 'Error al importar: ' + str(e)

                # self.invoice_id.update(newlines)
                # self.invoice_id.invoice_line_ids = new_lines

            if self.invoice_id:
                self.attach_to_account_move(self.invoice_id)

    def update_invoice(self):

        if self.xml_factura:
            invoice_xml = etree.fromstring(base64.b64decode(self.xml_factura))
            document_names = "FacturaElectronica|NotaCreditoElectronica|NotaDebitoElectronica|TiqueteElectronico"
            document_type = re.search(document_names, invoice_xml.tag).group(0)
            if self.invoice_id and document_type != 'TiqueteElectronico' and self.invoice_id.state == 'draft':
                self.invoice_id.load_xml_data()
            if self.invoice_id and document_type != 'TiqueteElectronico':
                self.attach_to_account_move(self.invoice_id)

    def attach_to_account_move(self, account_move):

        if self.pdf_factura:
            # Crear el attachment en account.move
            attachment = self.env['ir.attachment'].create({
                'name': self.pdf_factura_nombre,
                'type': 'binary',
                'datas': self.pdf_factura,
                'res_model': 'account.move',
                'res_id': account_move.id,
                'company_id': self.company_id.id,
                'mimetype': 'application/pdf',  # Cambia esto según el tipo MIME del archivo si lo conoces
            })
            self.invoice_id.message_main_attachment_id = attachment.id
            return attachment