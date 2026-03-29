# Copyright 2025 Manexware S.A.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
import json
import logging
from datetime import timedelta

from odoo import models, fields, _
from odoo.addons.smartolt_connector.models.connection import ConnectionSmartoltApi
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class Subscription(models.Model):
    _inherit = 'sale.order'

    subscription_device_ids = fields.One2many('project.task', 'sale_order_id', string="Dispositivos")
    fsm_task_id = fields.Many2one('project.task', string="Tarea de instalación")
    no_create_lote = fields.Boolean(string="No crear lote", default=False)

    def _create_installation_task(self):
        """Crear una orden FSM (tarea) al confirmar la suscripción"""
        project_id = self.env['project.project'].search([('is_fsm', '=', True)], limit=1)
        if not project_id:
            raise UserError("Debe existir un proyecto FSM marcado como proyecto ISP (is_fsm=True)")

        task_vals = {
            'name': f'Instalación de {self.partner_id.name}',
            'partner_id': self.partner_id.id,
            'project_id': project_id.id,
            'sale_order_id': self.id,
            'planned_date_begin': fields.Date.today(),
            'date_deadline': fields.Date.today() + timedelta(days=2),
            'subscription_service_address': self.partner_id.contact_address,
        }
        self.env['project.task'].create(task_vals)

    def action_authorize_service(self, external_id, zone, odb, onu_mode):
        self.ensure_one()
        message = ''
        # Validar estado y cuota
        installment = self.installment_ids.search([
            ('subscription_id', '=', self.id),
            ('name', '=', '100000')
        ], limit=1)

        if self.subscription_state == '3_progress' and installment and installment.state == 'paid':
            company = self.company_id or self.env.company
            conn = ConnectionSmartoltApi(
                company.smartolt_url,
                company.smartolt_api_key
            )
            try:
                authorize = self.action_authorize_onu(conn, external_id, zone, odb, onu_mode)
                if not authorize['state']:
                    message += _('⚠️ Error al Autorizar ONU:\n\n')
                    message += authorize['message']
                _logger.exception("Authorize state %s", authorize['state'])
            except Exception as e:
                _logger.exception("Error autorizar/habilitando ONU para %s", self.display_name)
                message = _("Ocurrió un error al autorizar/habilitar la ONU:\n%s") % str(e)
        else:
            message = _("La suscripción no está en progreso o la cuota inicial aún no está pagada.")

        self.display_message('Autorizar ONU', message)
        return message

    def action_activate_service(self, external_id):
        self.ensure_one()
        message = ''
        # Validar estado y cuota
        installment = self.installment_ids.search([
            ('subscription_id', '=', self.id),
            ('name', '=', '100000')
        ], limit=1)
        is_activate = False
        # if self.subscription_state == '3_progress' and installment and installment.state == 'paid':
        if external_id:
            company = self.company_id or self.env.company
            conn = ConnectionSmartoltApi(
                company.smartolt_url,
                company.smartolt_api_key
            )
            try:
                json_data = conn.enable_onu(external_id)
                if json_data.get('status') and json_data.get('response_code') == 'success':
                    message += _('🟢 ONU habilitada correctamente.\n\n')
                    message += json.dumps(json_data['data']['response'], indent=2, ensure_ascii=False)
                    self.activated = True
                    is_activate = True
                    self.task_id.onu_activated = True
                    self.subscription_state = '3_progress'
                    self.is_onu_olt_cut = False
                    self.reactivation_date = fields.Date.context_today(self)
                else:
                    message += _('⚠️ Error al habilitar ONU:\n\n')
                    message += json.dumps(json_data, indent=2, ensure_ascii=False)
                if self.plan_type in ['tv', 'duo']:
                    json_data_authorize = conn.enable_catv(external_id)
                    if json_data_authorize.get('status') and json_data_authorize.get(
                            'response_code') == 'success':
                        self.message_post(body='CATV activada en SmartOLT')
                    else:
                        self.message_post(body="Error activando CATV en SmartOLT")
                else:
                    json_data_authorize = conn.disable_catv(external_id)
                    if json_data_authorize.get('status') and json_data_authorize.get(
                            'response_code') == 'success':
                        self.message_post(body='CATV desactivada en SmartOLT')
                    else:
                        self.message_post(body="Error desactivando CATV en SmartOLT")
            except Exception as e:
                _logger.exception("Error habilitando ONU para %s", self.display_name)
                message = _("Ocurrió un error al habilitar la ONU:\n%s") % str(e)
        else:
            message = _("La suscripción no está en progreso o la cuota inicial aún no está pagada.")

        self.display_message('Habilitar ONU', message)
        return message, is_activate

    def action_inactivate_service(self, external_id):
        self.ensure_one()
        message = ''

        if not self.activated:
            message = _("La suscripción ya está deshabilitada o no fue activada.")
        else:
            company = self.company_id or self.env.company
            conn = ConnectionSmartoltApi(
                company.smartolt_url,
                company.get_smartolt_token()
            )
            try:
                json_data = conn.disable_onu(external_id)
                if json_data.get('status') and json_data.get('response_code') == 'success':
                    message += _('🟢 ONU deshabilitada correctamente.\n\n')
                    message += json.dumps(json_data['data']['response'], indent=2, ensure_ascii=False)
                    self.activated = False
                    self.task_id.onu_activated = False
                else:
                    message += _('⚠️ Error al deshabilitar ONU:\n\n')
                    message += json.dumps(json_data, indent=2, ensure_ascii=False)
                json_data_authorize = conn.disable_catv(external_id)
                if json_data_authorize.get('status') and json_data_authorize.get(
                        'response_code') == 'success':
                    self.message_post(body='CATV desactivada en SmartOLT')
                else:
                    self.message_post(body="Error desactivando CATV en SmartOLT")
            except Exception as e:
                _logger.exception("Error deshabilitando ONU para %s", self.display_name)
                message = _("Ocurrió un error al deshabilitar la ONU:\n%s") % str(e)

        self.display_message(_('Deshabilitar ONU'), message)
        return message

    def action_authorize_onu(self, conn, target_sn, zone, odb, onu_mode='Routing'):
        self.ensure_one()
        authorize = {
            'state': False,
            'message': ''
        }
        try:
            json_data = conn.unconfigured_onus()
            # _logger.info("Respuesta unconfigured_onus: %s", json_data)
            if json_data.get('status') and json_data.get('response_code') == 'success':
                onus = json_data['data']['response']
                onu_id = next((item for item in onus if item["sn"] == target_sn), None)
                if onu_id:
                    olt_id = onu_id['olt_id']
                    json_data_vlan = conn.get_vlans(olt_id)
                    # _logger.info("Respuesta get_vlans: %s", json_data_vlan)
                    if json_data_vlan.get('status') and json_data_vlan.get('response_code') == 'success':
                        vlans = json_data_vlan['data']['response']
                        # _logger.info("vlans: %s", vlans)
                        vlan_dict = next((item for item in vlans if item["scope"] == 'internet'), None)
                        # _logger.info("vlan_dict: %s", vlan_dict)
                        vlan = vlan_dict['vlan']
                        # _logger.info("vlan: %s", vlan)
                        upload_speed_profile_name = self.sale_plan_id.upload_speed_profile_name
                        download_speed_profile_name = self.sale_plan_id.download_speed_profile_name
                        payload_authorize = {
                            'olt_id': olt_id,
                            'pon_type': onu_id['pon_type'],
                            'board': str(onu_id['board']),
                            'port': str(onu_id['port']),
                            'sn': onu_id['sn'],
                            'onu_type': onu_id['onu_type_name'],
                            'onu_mode': onu_mode,
                            'vlan': vlan,
                            'zone': zone,
                            'odb': odb,
                            'name': self.partner_id.name,
                            'address_or_comment': self.partner_id.street,
                            'onu_external_id': onu_id['sn'],
                            'upload_speed_profile_name': upload_speed_profile_name,
                            'download_speed_profile_name': download_speed_profile_name
                        }
                        # _logger.info("Payload authorize_onu: %s", payload_authorize)
                        json_data_authorize = conn.authorize_onu(payload_authorize)
                        _logger.info("Respuesta authorize_onu: %s", json_data_authorize)
                        if json_data_authorize.get('status') and json_data.get('response_code') == 'success':
                            self.task_id.authorize_state = True
                            authorize.update({'state': True})
                        else:
                            self.task_id.authorize_state = False
                            authorize.update({'state': False})
            else:
                authorize.update({'state': False})
        except Exception as e:
            _logger.exception("Exception authorize_onu: %s", str(e))
            authorize.update({'state': False, 'message': str(e)})
        return authorize

    def action_delete_service(self, external_id):
        self.ensure_one()
        message = ''

        if not self.task_id.authorize_state:
            raise UserError(_("La suscripción ya está eliminada o no fue autorizada."))

        company = self.company_id or self.env.company
        conn = ConnectionSmartoltApi(
            company.smartolt_url,
            company.get_smartolt_token()
        )
        try:
            json_data = conn.delete_onu(external_id)
            if json_data.get('status') and json_data.get('response_code') == 'success':
                message += _('🟢 ONU eliminada correctamente.\n\n')
                message += json.dumps(json_data['data']['response'], indent=2, ensure_ascii=False)
                self.activated = False
                self.task_id.onu_activated = False
                self.task_id.authorize_state = False
            else:
                message += _('⚠️ Error al eliminar ONU:\n\n')
                message += json.dumps(json_data, indent=2, ensure_ascii=False)
        except Exception as e:
            _logger.exception("Error eliminando ONU para %s", self.display_name)
            message = _("Ocurrió un error al eliminar la ONU:\n%s") % str(e)

        self.display_message(_('Eliminar ONU'), message)
        return message

    def action_open_service_orders(self):
        """Abrir la vista tree de todas las órdenes de servicio."""
        self.ensure_one()
        action = self.env["ir.actions.actions"]._for_xml_id('industry_fsm.project_task_action_all_fsm')
        action['domain'] =  [('contract_id', '=', self.id)]
        return action

    def mass_create_lote(self):
        # self.with_delay().action_create_lote_individual()
        subscriptions = self.search([('subscription_state', 'in' ,['3_progress']),
                     ('onu_serial_id', '=', False), ('no_create_lote', '=', False)], limit=1000)
        base = fields.Datetime.now()
        spacing_seconds = 10  # ~900/h aprox (3600/4)
        for i, subscription in enumerate(subscriptions):
            eta = base + timedelta(seconds=i * spacing_seconds)
            subscription.with_delay(eta=eta).action_create_lote_individual()

    def action_create_lote(self):
        # self.with_delay().action_create_lote_individual()
        self.action_create_lote_individual()


    def action_create_lote_individual(self):
        Product = self.env['product.product']
        Lot = self.env['stock.lot']
        Quant = self.env['stock.quant']

        for record in self:
            if not record.serial_no or record.onu_serial_id:
                continue

            company = record.company_id
            onu_type = record.onu_type

            try:
                if not onu_type:
                    conn = ConnectionSmartoltApi(
                        company.smartolt_url,
                        company.smartolt_api_key
                    )

                    json_data = conn.get_onu_full_status_info(record.serial_no)

                    if not json_data:
                        record.message_post(
                            body=f"⚠️ SmartOLT devolvió respuesta vacía para el serial {record.serial_no}"
                        )
                        record.no_create_lote = True
                        continue

                    data = json_data.get('data')
                    if not data:
                        record.message_post(
                            body=f"⚠️ SmartOLT no devolvió 'data' para el serial {record.serial_no}<br/>Respuesta: {json_data}"
                        )
                        record.no_create_lote = True
                        continue

                    full_status_json = data.get('full_status_json')
                    if not full_status_json:
                        record.message_post(
                            body=f"⚠️ No existe 'full_status_json' para el serial {record.serial_no}<br/>Respuesta: {json_data}"
                        )
                        record.no_create_lote = True
                        continue

                    details = full_status_json.get('ONU details')
                    if not details:
                        record.message_post(
                            body=f"⚠️ No existe 'ONU details' para el serial {record.serial_no}<br/>Data: {full_status_json}"
                        )
                        record.no_create_lote = True
                        continue

                    onu_type = details.get('Type')
                    if not onu_type:
                        record.message_post(
                            body=f"⚠️ No se pudo obtener el tipo de ONU para el serial {record.serial_no}<br/>Details: {details}"
                        )
                        record.no_create_lote = True
                        continue

                product = Product.search([('name', '=', onu_type)], limit=1)

                if not product:
                    product = Product.create({
                        'name': onu_type,
                        'type': 'product',
                        'tracking': 'serial',
                    })

                location = company.customer_location_id
                if not location:
                    record.message_post(
                        body=f"❌ La compañía {company.display_name} no tiene ubicación de cliente configurada"
                    )
                    record.no_create_lote = True
                    continue

                # Buscar lote existente
                lot = Lot.search([
                    ('name', '=', record.serial_no),
                    ('product_id', '=', product.id)
                ], limit=1)

                if not lot:
                    lot = Lot.create({
                        'name': record.serial_no,
                        'product_id': product.id,
                    })

                # Buscar quant existente
                existing_quant = Quant.search([
                    ('product_id', '=', product.id),
                    ('location_id', '=', location.id),
                    ('lot_id', '=', lot.id),
                ], limit=1)

                if not existing_quant:
                    Quant.create({
                        'product_id': product.id,
                        'location_id': location.id,
                        'lot_id': lot.id,
                        'quantity': 1.0,
                    })

                record.onu_serial_id = lot.id

            except Exception as e:
                record.message_post(
                    body=f"❌ ERROR creando lote para serial {record.serial_no}:<br/>{str(e)}"
                )
                record.no_create_lote = True