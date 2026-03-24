# -*- coding: utf-8 -*-

import logging
import poplib
import socket
import base64
import re
import email


from imaplib import IMAP4, IMAP4_SSL
from poplib import POP3, POP3_SSL
from socket import gaierror, timeout
from ssl import SSLError

from odoo import api, fields, models, tools, _
from odoo.exceptions import UserError
from datetime import date

from lxml import etree
from email.header import decode_header

_logger = logging.getLogger(__name__)

MAX_POP_MESSAGES = 50
MAIL_TIMEOUT = 60
poplib._MAXLINE = 65536


IMAP4._create_socket = lambda self, timeout=MAIL_TIMEOUT: socket.create_connection((self.host or None, self.port), timeout)


class FetchmailServer(models.Model):
    """Importación de facturas de proveedores desde correo electrónico"""

    _name = 'cr_electronic_invoice_servers'
    _description = 'Servidor de Facturas entrantes'
    _order = 'priority'

    name = fields.Char('Nombre', required=True)
    active = fields.Boolean('Active', default=True)
    state = fields.Selection([
        ('draft', 'No confirmado'),
        ('done', 'Confirmado'),
    ], string='Estado', index=True, readonly=True, copy=False, default='draft')
    server = fields.Char(string='Nombre del servidor', readonly=True, help="Dominio o IP del servidor")
    port = fields.Integer(string='Puerto', readonly=True)
    server_type = fields.Selection([
        ('pop', 'POP Server'),
        ('imap', 'IMAP Server'),
        ('local', 'Local Server'),
    ], string='Tipo de servidor', index=True, required=True, default='pop')
    is_ssl = fields.Boolean('SSL/TLS', help="Connections are encrypted with SSL/TLS through a dedicated port (default: IMAPS=993, POP3S=995)")
    attach = fields.Boolean('Conservar adjuntos', default=True)
    original = fields.Boolean('Mantener original', default=True)
    date = fields.Datetime(string='Última revisión', readonly=True)
    user = fields.Char(string='Usuario', readonly=True)
    password = fields.Char(readonly=True)
      
    priority = fields.Integer(string='Prioridad', readonly=True, help="Defines the order of processing, lower values mean higher priority", default=5)
    correos_ids = fields.One2many("cr_electronic_invoice_emails", inverse_name="server_id", string="Correos importados", required=False)
    configuration = fields.Text('Configuración', readonly=True)
    script = fields.Char(readonly=True, default='/mail/static/scripts/odoo-mailgate.py')
    log = fields.Text(string='Log')
    company_id = fields.Many2one(
        'res.company', required=True, default=lambda self: self.env.company
    )

    @api.onchange('server_type', 'is_ssl')
    def onchange_server_type(self):
        self.port = 0
        if self.server_type == 'pop':
            self.port = self.is_ssl and 995 or 110
        elif self.server_type == 'imap':
            self.port = self.is_ssl and 993 or 143
    
        conf = {
            'dbname': self.env.cr.dbname,
            'uid': self.env.uid,

        }
        self.configuration = """Use the below script with the following command line options with your Mail Transport Agent (MTA)
odoo-mailgate.py --host=HOSTNAME --port=PORT -u %(uid)d -p PASSWORD -d %(dbname)s
Example configuration for the postfix mta running locally:
/etc/postfix/virtual_aliases: @youdomain odoo_mailgate@localhost
/etc/aliases:
odoo_mailgate: "|/path/to/odoo-mailgate.py --host=localhost -u %(uid)d -p PASSWORD -d %(dbname)s"
        """ % conf

    @api.model_create_multi
    def create(self, vals_list):
        res = super(FetchmailServer, self).create(vals_list)
        self._update_cron()
        return res

    def write(self, values):
        res = super(FetchmailServer, self).write(values)
        self._update_cron()
        return res

    def unlink(self):
        res = super(FetchmailServer, self).unlink()
        self._update_cron()
        return res

    def set_draft(self):
        self.write({'state': 'draft'})
        return True
    
    def connect(self):
        self.ensure_one()
        if self.server_type == 'imap':
            if self.is_ssl:
                connection = IMAP4_SSL(self.server, int(self.port))
            else:
                connection = IMAP4(self.server, int(self.port))
            self._imap_login(connection)
        elif self.server_type == 'pop':
            if self.is_ssl:
                connection = POP3_SSL(self.server, int(self.port), timeout=MAIL_TIMEOUT)
            else:
                connection = POP3(self.server, int(self.port), timeout=MAIL_TIMEOUT)

            connection.user(self.user)
            connection.pass_(self.password)
        return connection

    def _imap_login(self, connection):
        """Authenticate the IMAP connection.

        Can be overridden in other module for different authentication methods.

        :param connection: The IMAP connection to authenticate
        """
        self.ensure_one()
        connection.login(self.user, self.password)

    def button_confirm_login(self):
        for server in self:
            try:
                connection = server.connect()
                server.write({'state': 'done'})
            except UnicodeError as e:
                raise UserError(_("Invalid server name !\n %s", tools.ustr(e)))
            except (gaierror, timeout, IMAP4.abort) as e:
                raise UserError(_("No response received. Check server information.\n %s", tools.ustr(e)))
            except (IMAP4.error, poplib.error_proto) as err:
                raise UserError(_("Server replied with following exception:\n %s", tools.ustr(err)))
            except SSLError as e:
                raise UserError(_("An SSL exception occurred. Check SSL/TLS configuration on server port.\n %s", tools.ustr(e)))
            except (OSError, Exception) as err:
                _logger.info("Failed to connect to %s server %s.", server.server_type, server.name, exc_info=True)
                raise UserError(_("Connection test failed: %s", tools.ustr(err)))
            finally:
                try:
                    if connection:
                        if server.server_type == 'imap':
                            connection.close()
                        elif server.server_type == 'pop':
                            connection.quit()
                except Exception:
                    # ignored, just a consequence of the previous exception
                    pass
        return True

    @api.model
    def _fetch_mails(self):
        """ Method called by cron to fetch mails from servers """
        return self.search([('state', '=', 'done'), ('server_type', 'in', ['pop', 'imap'])]).fetch_mail()

    def fetch_mail(self):

        #MailThread = self.env['mail.thread']
        correo = self.env['cr_electronic_invoice_emails']
        partner_id = False
        for server in self:
            _logger.info('start checking for new emails on %s server %s', server.server_type, server.name)
            count, failed = 0, 0
            server.log = 'Sincronizando....'
            imap_server = None
            info = {}
            
            if server.server_type == 'imap':
                try:
                    imap_server = server.connect()
                    imap_server.select()
                    result, datacorreos = imap_server.search(None, '(UNSEEN)')
                    numero = 0
                    for num in datacorreos[0].split():
                        _logger.info('# Correo:...... %s.', numero)
                        vals = {}
                        numero += 1
                        result, datacorreo = imap_server.fetch(num, '(RFC822)')
                        #imap_server.store(num, '-FLAGS', '\\Seen')
                        estado = ''
                        if result:                            
                            log = ''
                            if result == 'OK':
                            
                                _logger.info('Correo Entrante (result):...... %s.',result)   
                                raw_email = datacorreo[0][1]
                                email_message = email.message_from_bytes(raw_email)
                            
                                from_email = email_message['from']
                                
                                #sender = re.search(r'[\w.+-]+@[\w-]+\.[\w.-]+', from_email)
                                
                                sender = re.findall(r"[a-z0-9\.\-+_]+@[a-z0-9\.\-+_]+\.[a-z]+", from_email)
                                
                                body = self._extract_body(email_message)
                                
                                attachments = self._extract_attachments(email_message)
                                
                                
                                if attachments:
                                    pdf_factura_nombre = ''
                                    
                                    for attachment in attachments:
                                        attachment['name'] = ''.join(
                                            part.decode(enc or 'utf-8') if isinstance(part, bytes) else part
                                            for part, enc in decode_header(attachment['name'])
                                        )
                                        _logger.info('Ajunto nombre:...... %s.',attachment['name'])                                                                            
                                        extension = attachment['name'][-3:]
                                        if extension == 'PDF' or extension == 'pdf':
                                            pdf_factura_nombre = attachment['name']
                                            pdf_factura = attachment['datas']

                                    
                                    for attachment in attachments:
                                        _logger.info('Ajunto nombre:...... %s.',attachment['name'])                                    
                                        
                                        
                                        extension = attachment['name'][-3:]
                                        _logger.info('Ajunto extension:...... %s.',extension)
                                                                                   
                                        
                                        if extension == 'xml' or extension == 'XML':
                                            info = {}
                                            
                                            
                                            invoice_xml = etree.fromstring(base64.b64decode(attachment['datas']))
                                            namespaces = invoice_xml.nsmap
                                            inv_xmlns = namespaces.pop(None)
                                            namespaces['inv'] = inv_xmlns
                                            invalido = False
                                            
                                            try:
                                                identificacion = invoice_xml.xpath("inv:Receptor/inv:Identificacion/inv:Numero", namespaces=namespaces)[0].text
                                            
                                                company_vat = self.env['res.company'].search([('vat', '=', identificacion)])
                                                
                                                if company_vat.vat == identificacion:
                                                    invalido = False
                                                else:
                                                    invalido = True
                                                    
                                            except Exception:
                                                pass
                                                invalido = True
                                            
                                            if invalido == False and company_vat.vat == identificacion:
                                                
                                                number_electronic = invoice_xml.xpath("inv:Clave", namespaces=namespaces)[0].text    
                                                numero_factura = self.env['account.move'].sudo().search([('number_electronic', '=', number_electronic)], limit=1)
                                                
                                                
                                                try:
                                                    receptor_node = invoice_xml.xpath("inv:Receptor/inv:Identificacion/inv:Numero", namespaces=namespaces)[0].text
                                                    proveedor_node = invoice_xml.xpath("inv:Emisor/inv:Identificacion/inv:Numero", namespaces=namespaces)[0].text
                                                    fecha = invoice_xml.xpath("inv:FechaEmision", namespaces=namespaces)[0].text
                                                    #partner_id = self.env['res.partner'].sudo().search([('vat', '=', proveedor_node)], limit=1)
                                                    moneda = invoice_xml.xpath("inv:ResumenFactura/inv:CodigoTipoMoneda/inv:CodigoMoneda", namespaces=namespaces)[0].text
    
                                                    partner_id = self.env['res.partner'].search([('vat', '=', proveedor_node)], limit=1)
                                                    currency = self.env['res.currency'].search([('name', '=', moneda)], limit=1)
                                                    info['vat'] = invoice_xml.xpath("inv:Emisor/inv:Identificacion/inv:Numero", namespaces=namespaces)[0].text
                                                    _logger.info('Moneda:...... %s.', moneda)
                                                    _logger.info('currency:...... %s.', currency.id)
                                                    _logger.info('vat:...... %s.', info['vat'])
    
                                                    
                                                except Exception as e:
                                                    log = '- Error: ' + str(e)
                                                    _logger.info('ERROR:....%s', log)
                                                    
                                                if len(partner_id) > 0:
                                                        
                                                    partner_id = partner_id.id
                                                else:
                                                    try:
                                                        info['name'] = invoice_xml.xpath("inv:Emisor/inv:Nombre", namespaces=namespaces)[0].text
                                                        info['phone'] = invoice_xml.xpath("inv:Emisor/inv:Telefono/inv:NumTelefono",
                                                                                          namespaces=namespaces)[0].text or False
                                                        info['email'] = invoice_xml.xpath("inv:Emisor/inv:CorreoElectronico",
                                                                                          namespaces=namespaces)[0].text or False
                                                        info['lang'] = 'es_CR'
                                        
                                                        # Se agrega manualmente la información ya que no se puede obtener del XML
                                                        condicionventa = invoice_xml.xpath("inv:CondicionVenta", namespaces=namespaces)[0].text
                                                        
                                                        if condicionventa == '01':
                                                            info['property_payment_term_id'] = 1
                                                        elif condicionventa == '02':
                                                            info['property_payment_term_id'] = 2
                                                        else:
                                                            info['property_payment_term_id'] = 1
                                                            
                                                        metodopago = invoice_xml.xpath("inv:ResumenFactura/inv:MedioPago/inv:TipoMedioPago", namespaces=namespaces)[0].text
                                                        payment_methods_id = self.env['payment.methods'].search([('sequence', '=', metodopago)], limit=1).id
                                                        info['payment_methods_id'] = payment_methods_id
                                                        
                                                        info['property_product_pricelist'] = 1
                                                        
                                                        info['property_supplier_payment_term_id'] = condicionventa
                                        
                                                        # País
                                                        info['country_id'] = self.env['res.country'].search([('code', '=', 'CR')], limit=1).id
                                        
                                                        # Provincia
                                                        provincia = invoice_xml.xpath("inv:Emisor/inv:Ubicacion/inv:Provincia", namespaces=namespaces)[0].text
                                                        state_id = self.env['res.country.state'].search([('code', '=', provincia)], limit=1).id
                                                        info['state_id'] = state_id
                                        
                                                        # Cantón
                                                        canton = invoice_xml.xpath("inv:Emisor/inv:Ubicacion/inv:Canton", namespaces=namespaces)[0].text
                                                        county_id = self.env['res.country.county'].search([('code', '=', canton),
                                                                                                           ('state_id', '=', state_id)], limit=1).id
                                                        info['county_id'] = county_id
                                        
                                                        # Distrito
                                                        distrito = invoice_xml.xpath("inv:Emisor/inv:Ubicacion/inv:Distrito", namespaces=namespaces)[0].text
                                                        district_id = self.env['res.country.district'].search([('code', '=', distrito),
                                                                                                               ('county_id', '=', county_id)], limit=1).id
                                                        info['district_id'] = district_id
                                        
                                                        actividad_economica = invoice_xml.xpath("inv:CodigoActividadEmisor", namespaces=namespaces)[0].text
                                                        info['activity_id'] = self.env['economic.activity'].search([('code', '=', actividad_economica)],
                                                                                                                   limit=1).id
                                                        
                                                        
                                                        partner_id = self.env['res.partner'].create(info).id
                                                    except Exception as e:
                                                        log = '-- Error: ' + str(e)
                                                        _logger.info('ERROR Creando proveedor:....%s', log)
                                                        
                                                company_id = self.env['res.company'].sudo().search([('vat', '=', receptor_node)], limit=1)
                                                    
                                                try:
                                                    if company_id:
                                                                
                                                        if numero_factura:
                                                            estado = 'ignorar'
                                                            log = 'Factura ya existe'
                                                        else:
                                                            estado = 'pendiente'
                                                        
                                                        xml_factura_nombre = attachment['name']
                                                        xml_factura = attachment['datas']
                                                        
                                                        if pdf_factura_nombre:
                                                            vals = {'server_id': server.id,
                                                                    'name' : number_electronic,
                                                                    'partner_id' : partner_id,
                                                                    'currency_id' : currency.id,
                                                                    'fecha' : fecha,
                                                                    'email' : sender[0],
                                                                    'email_body': body,
                                                                    'xml_factura_nombre': xml_factura_nombre,
                                                                    'xml_factura': xml_factura,
                                                                    'pdf_factura_nombre': pdf_factura_nombre or '',
                                                                    'pdf_factura': pdf_factura or '',
                                                                    'estado': estado,
                                                                    'log': log,
                                                                    'company_id': server.company_id.id
                                                                    }
                                                        else:
                                                            vals = {'server_id': server.id,
                                                                    'name' : number_electronic,
                                                                    'partner_id' : partner_id,
                                                                    'currency_id' : currency.id,
                                                                    'fecha' : fecha,
                                                                    'email' : sender[0],
                                                                    'email_body': body,
                                                                    'xml_factura_nombre': xml_factura_nombre,
                                                                    'xml_factura': xml_factura,
                                                                    'estado': estado,
                                                                    'log': log,
                                                                    'company_id': server.company_id.id
                                                                    }
                                                    else:
                                                        estado = 'error'
                                                        log = 'Error en compañía'
                                                        vals = {'server_id': server.id,
                                                                'name' : number_electronic,
                                                                'partner_id' : partner_id,
                                                                'currency_id' : currency.id,
                                                                'fecha' : fecha,
                                                                'email' : sender[0],
                                                                'email_body': body,
                                                                'estado': 'ignorar',
                                                                'log': 'No está emitida para esta empresa',
                                                                'company_id': server.company_id.id

                                                                }
                                                                
                                                except Exception as e:
                                                    log = '---Error: ' + str(e)
                                                    _logger.info('ERROR chequeo compañía:....%s', log) 
                                                    estado = 'error'
                                                    vals = {'name': sender,
                                                            'server_id': server.id,
                                                            'fecha' : fecha,
                                                            'email' : sender[0],
                                                            'email_body': body,
                                                            'estado': 'error',
                                                            'log': log,
                                                            'company_id': server.company_id.id
                                                            }    
                                                
                                        
                                
                                                nueva_factura = correo.create(vals)
                                                    
                                                _logger.info('*****CREAR FACTURA PROVEEDOR*****')
                                                if estado == 'pendiente':
                                                    nueva_factura.crear_factura()
                                    
                        _logger.info('*****ESTADO CORREO*****:...%s', estado)
                        if estado != 'error':
                            _logger.info('-----marcar como leído')
                            #imap_server.store(num, '+FLAGS', '\Seen')
                            
                        
                    _logger.info("Descargados %d correos(s) de %s server %s; %d correctos, %d incorrectos.", count, server.server_type, server.name, (count - failed), failed)
                except Exception as e:
                    _logger.info("Fallo general al conectarse al servidor %s server %s. ERROR:%s", server.server_type, server.name, str(e), exc_info=True)
                    pass
                finally:
                    if imap_server:
                        imap_server.close()
                        imap_server.logout()
            elif server.server_type == 'pop':
                _logger.info("Importación de facturas de proveedores disponible solo para protocolo IMAP")
            server.write({'date': fields.Datetime.now()})
            server.log = 'Sincronizado el ' + str(fields.Datetime.now())
        return True

    def _extract_body(self, email_message):
        body = ''

        for part in email_message.walk():
            if part.get_content_type() in ['text/plain', 'text/html']:
                payload = part.get_payload(decode=True)

                if not payload:
                    continue

                charset = part.get_content_charset()

                if not charset:
                    charset = 'utf-8'  # fallback seguro

                try:
                    body = payload.decode(charset, errors='ignore')
                except Exception:
                    body = payload.decode('utf-8', errors='ignore')

                break

        return body
    
    def _extract_attachments(self, email_message):
        # Extract attachments
        attachments = []
        _logger.debug('-----EXTRAER ADJUNTOS-------')

        for part in email_message.walk():
            #_logger.debug('-----EXTRAER part-------%s', part)
            if part.get_content_disposition() == 'attachment':
                attachment_data = part.get_payload(decode=True)
                
                
                _logger.debug('-----EXTRAER name-------%s', part.get_filename())

                attachments.append({
                    'name': part.get_filename(),
                    'datas': base64.b64encode(attachment_data),
                    'datas_fname': part.get_filename(),
                })
                
        return attachments

    @api.model
    def _update_cron(self):
        if self.env.context.get('fetchmail_cron_running'):
            return
        try:
            # Enabled/Disable cron based on the number of 'done' server of type pop or imap
            cron = self.env.ref('fetchmail.ir_cron_mail_gateway_action')
            cron.toggle(model=self._name, domain=[('state', '=', 'done'), ('server_type', 'in', ['pop', 'imap'])])
        except ValueError:
            pass


class EmailScan(models.AbstractModel):
    _inherit = 'mail.thread'

    def scan_incoming_email(self, email_message):
        # Add your custom email scanning logic here
        # 'email_message' is the Odoo record of the received email
        # You can access its fields like email_message.subject, email_message.subject, etc.
        # Implement your custom logic to scan the email content, attachments, etc.
        # You may want to raise alerts, log information, or take other actions based on your scanning results.
        
        _logger.debug('-----VERIFICACIÓN DE FACTURAS DE PROVEEDOR-------')
        _logger.debug('email_message:..... %s', str(email_message))

        
        if email_message:
            subject = email_message.subject
            body = email_message.subject
            vals = {'name' : subject,
                    'email_body': body}
            
            nueva_factura = self.env['cr_electronic_invoice_emails'].create(vals)
            
            _logger.debug('email_message:..... %s', str(nueva_factura))
        pass

