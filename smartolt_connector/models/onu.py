# -*- coding: utf-8 -*-
import base64
import logging

from odoo import models, fields, api, _
from odoo.addons.smartolt_connector.models.connection import ConnectionSmartoltApi
from odoo.exceptions import UserError
from odoo.modules.module import get_module_resource

_logger = logging.getLogger(__name__)


class SmartOLTOnu(models.Model):
    _name = "smartolt.onu"
    _description = "ONU"
    _rec_name = "sn"

    sn = fields.Char("SN/MAC")
    name = fields.Char("Nombre")
    external_id = fields.Char("ONU")
    unique_external_id = fields.Char("Unique External ID")
    status = fields.Char(string="Status")
    administrative_status = fields.Char(string="Administrative Status")
    authorization_date = fields.Datetime("Auth Date")
    signal = fields.Char("Signal Quality")
    signal_1310 = fields.Char("Signal 1310 nm")
    signal_1490 = fields.Char("Signal 1490 nm")
    board = fields.Char("Board")
    port = fields.Char("Port")
    pon_type = fields.Char("PON Type")
    ip_address = fields.Char("IP Address")
    default_gateway = fields.Char("Default Gateway")
    subnet_mask = fields.Char("Subnet Mask")
    dns1 = fields.Char("DNS 1")
    dns2 = fields.Char("DNS 2")
    latitude = fields.Float("Latitude")
    longitude = fields.Float("Longitude")
    mode = fields.Char("Mode")
    wan_mode = fields.Char("WAN Mode")
    username = fields.Char("Username")
    password = fields.Char("Password")
    address = fields.Char("Address")
    contact = fields.Char("Contact")
    olt_id = fields.Many2one("smartolt.olt", string="OLT")
    zone_id = fields.Many2one("smartolt.zone", string="Zone")
    odb_name = fields.Char("ODB")
    odb_port = fields.Char("ODB Port")
    odb_id = fields.Char("ODB ID")
    olt_id_value = fields.Char("OLT ID")
    onu_type_id = fields.Many2one("smartolt.onu.type", string="ONU Type")
    catv = fields.Char(string="TV")
    status_icon_html = fields.Html("Estado", compute="_compute_status_icon_html", sanitize=False)
    last_status_change = fields.Datetime("Last Status Change")
    status_message = fields.Json()
    running_config = fields.Text()
    traffic_image_daily = fields.Binary("Imagen", compute="_compute_traffic_image_daily")
    signal_image_weekly = fields.Binary("Imagen", compute="_compute_signal_image_weekly")
    upload_speed_profile_name = fields.Char("Upload", compute="_compute_speed_profile")
    download_speed_profile_name = fields.Char("Download")
    image = fields.Binary("Imagen")

    custom_template_name = fields.Char("Custom Template")
    iptv = fields.Char("IPTV")
    iptv_allowed_macs = fields.Char("IPTV Allowed MACs")
    iptv_cvlan = fields.Char("IPTV CVLAN")
    iptv_download_speed = fields.Char("IPTV Download Speed")
    iptv_filtered_macs = fields.Char("IPTV Filtered MACs")
    iptv_service_port = fields.Char("IPTV Service Port")
    iptv_svlan = fields.Char("IPTV Service VLAN")
    iptv_tag_transform_mode = fields.Char("IPTV Tag Transform Mode")
    iptv_upload_speed = fields.Char("IPTV Upload Speed")
    iptv_vlan = fields.Char("IPTV VLAN")
    mgmt_ip_address = fields.Char("IP Address")
    mgmt_ip_cvlan = fields.Char("IP CVLAN")
    mgmt_ip_default_gateway = fields.Char("IP Default Gateway")
    mgmt_ip_dns1 = fields.Char("IP DNS1")
    mgmt_ip_dns2 = fields.Char("IP DNS2")
    mgmt_ip_mode = fields.Char("IP Mode")
    mgmt_ip_service_port = fields.Char("IP Service Port")
    mgmt_ip_subnet_mask = fields.Char("IP Subnet Mask")
    mgmt_ip_svlan = fields.Char("IP Service VLAN")
    mgmt_ip_tag_transform_mode = fields.Char("IP Tag Transform Mode")
    mgmt_ip_vlan = fields.Char("IP VLAN")
    olt_name = fields.Char("OLT Name")
    onu_type_name = fields.Char("ONU Type")
    tr069 = fields.Char("TR069")
    tr069_profile = fields.Char("TR069 Profile")
    vlan = fields.Char("VLAN")
    voip_ip_address = fields.Char("IP Address")
    voip_ip_cvlan = fields.Char("IP CVLAN")
    voip_ip_default_gateway = fields.Char("IP Default Gateway")
    voip_ip_dns1 = fields.Char("IP DNS1")
    voip_ip_dns2 = fields.Char("IP DNS2")
    voip_ip_mode = fields.Char("IP Mode")
    voip_ip_service_port = fields.Char("IP Service Port")
    voip_ip_subnet_mask = fields.Char("IP Subnet Mask")
    voip_ip_svlan = fields.Char("IP Service VLAN")
    voip_ip_tag_transform_mode = fields.Char("IP Tag Transform Mode")
    voip_ip_vlan = fields.Char("IP VLAN")
    zone_name = fields.Char("Zone Name")
    status_no = fields.Integer(default=0)

    # ethernet_port_ids = fields.One2many("smartolt.ethernet", "onu_id", string="Ethernet Ports")
    # wifi_port_ids = fields.One2many("smartolt.wifi", "onu_id", string="WiFi Ports")
    # service_port_ids = fields.One2many("smartolt.service", "onu_id", string="Service Ports")

    @api.depends('status')
    def _compute_status_icon_html(self):
        for rec in self:
            if rec.status and rec.status.lower() == "online":
                rec.status_icon_html = '<span style="color:green;"><i class="fa fa-globe"></i> Online</span>'
            elif rec.status and rec.status.lower() == "offline":
                rec.status_icon_html = '<span style="color:gray;"><i class="fa fa-globe"></i> Offline</span>'
            elif rec.status and rec.status.lower() == "power fail":
                rec.status_icon_html = '<span style="color:black;"><i class="fa fa-plug"></i> Offline</span>'
            elif rec.status and rec.status.lower() == "los":
                rec.status_icon_html = '<span style="color:red;"><i class="fa fa-unlink"></i> Offline</span>'
            else:
                rec.status_icon_html = '<span style="color:gray;"><i class="fa fa-question-circle"></i> Unknown</span>'

    @api.model
    def _search(self, args, offset=0, limit=None, order=None, count=False, access_rights_uid=None):
        record_ids = super(SmartOLTOnu, self)._search(
            args, offset=offset, limit=limit, order=order,
            access_rights_uid=access_rights_uid
        )
        if not record_ids and args:
            search_term = ''
            for cond in args:
                if isinstance(cond, (list, tuple)) and cond[0] == "sn":
                    search_term = cond[2]
                    _logger.info("Buscando ONU en SmartOLT por SN=%s", search_term)

            conn = ConnectionSmartoltApi(self.env.company.smartolt_url, self.env.company.smartolt_api_key)
            try:
                resp = conn.get_onus_details_by_sn(onu_sn=search_term)
                if resp['status_code'] != 200:
                    raise UserError(_("Error al invocar API: %s - %s") % (resp['status_code'], resp['error']))

                data = resp['data']['onus']
                if not isinstance(data, list):
                    raise UserError(_("La respuesta de SmartOLT no contiene una lista válida."))
                onu = self.create(self.create_onu_vals(data[0]))
                ethernet_ports = item.get('ethernet_ports')
                service_ports = item.get('service_ports')
                voip_service = item.get('voip_service')
                voip_ports = item.get('voip_ports')
                onu.write({
                    'ethernet_ports': ethernet_ports,
                    'service_ports': service_ports,
                    'voip_service': voip_service,
                    'voip_ports': voip_ports,
                })
            except Exception as e:
                _logger.info(f"Error Buscando ONU en SmartOLT por SN=%s {e}", search_term)
        return record_ids

    def refresh_details(self, onu_sn: str):
        conn = ConnectionSmartoltApi(self.env.company.smartolt_url, self.env.company.smartolt_api_key)
        try:
            resp = conn.get_onus_details_by_sn(onu_sn=onu_sn)
            if resp['status_code'] != 200:
                raise UserError(_("Error al invocar API: %s - %s") % (resp['status_code'], resp['error']))

            data = resp['data']['onus']
            if not isinstance(data, list):
                raise UserError(_("La respuesta de SmartOLT no contiene una lista válida."))
            onu = self.write(self.create_onu_vals(data[0]))
            ethernet_ports = item.get('ethernet_ports')
            service_ports = item.get('service_ports')
            voip_service = item.get('voip_service')
            voip_ports = item.get('voip_ports')
            onu.write({
                'ethernet_ports': ethernet_ports,
                'service_ports': service_ports,
                'voip_service': voip_service,
                'voip_ports': voip_ports,
            })
        except Exception as e:
            _logger.info(f"Error Buscando ONU en SmartOLT por SN=%s {e}", onu_sn)

    def create_onu_vals(self, item):
        zone_id = self.env['smartolt.zone'].search([('external_id', '=', item.get('zone_id'))], limit=1)
        onu_type_id = self.env['smartolt.onu.type'].search([('external_id', '=', item.get('onu_type_id'))], limit=1)
        olt_id = self.env['smartolt.olt'].search([('external_id', '=', item.get('olt_id'))], limit=1)
        vals = {
            'image': self._get_default_image(),
            'address': item.get('address'),
            'administrative_status': item.get('administrative_status'),
            'authorization_date': item.get('authorization_date'),
            'board': item.get('board'),
            'catv': item.get('catv'),
            'contact': item.get('contact'),
            'custom_template_name': item.get('custom_template_name'),
            'default_gateway': item.get('default_gateway'),
            'dns1': item.get('dns1'),
            'dns2': item.get('dns2'),
            'ip_address': item.get('ip_address'),
            'iptv': item.get('iptv'),
            'iptv_allowed_macs': item.get('iptv_allowed_macs'),
            'iptv_cvlan': item.get('iptv_cvlan'),
            'iptv_download_speed': item.get('iptv_download_speed'),
            'iptv_filtered_macs': item.get('iptv_filtered_macs'),
            'iptv_service_port': item.get('iptv_service_port'),
            'iptv_svlan': item.get('iptv_svlan'),
            'iptv_tag_transform_mode': item.get('iptv_tag_transform_mode'),
            'iptv_upload_speed': item.get('iptv_upload_speed'),
            'iptv_vlan': item.get('iptv_vlan'),
            'latitude': item.get('latitude'),
            'longitude': item.get('longitude'),
            'mgmt_ip_address': item.get('mgmt_ip_address'),
            'mgmt_ip_cvlan': item.get('mgmt_ip_cvlan'),
            'mgmt_ip_default_gateway': item.get('mgmt_ip_default_gateway'),
            'mgmt_ip_dns1': item.get('mgmt_ip_dns1'),
            'mgmt_ip_dns2': item.get('mgmt_ip_dns2'),
            'mgmt_ip_mode': item.get('mgmt_ip_mode'),
            'mgmt_ip_service_port': item.get('mgmt_ip_service_port'),
            'mgmt_ip_subnet_mask': item.get('mgmt_ip_subnet_mask'),
            'mgmt_ip_svlan': item.get('mgmt_ip_svlan'),
            'mgmt_ip_tag_transform_mode': item.get('mgmt_ip_tag_transform_mode'),
            'mgmt_ip_vlan': item.get('mgmt_ip_vlan'),
            'mode': item.get('mode'),
            'name': item.get('name'),
            'odb_name': item.get('odb_name'),
            'odb_port': item.get('odb_port'),
            'olt_id': olt_id.id,
            'olt_name': item.get(''),
            'external_id': item.get('onu'),
            'onu_type_id': onu_type_id.id,
            'onu_type_name': item.get('onu_type_name'),
            'password': item.get('password'),
            'pon_type': item.get('pon_type'),
            'port': item.get('port'),
            'signal': item.get('signal'),
            'signal_1310': item.get('signal_1310'),
            'signal_1490': item.get('signal_1490'),
            'sn': item.get('sn'),
            'status': item.get('status'),
            'subnet_mask': item.get('subnet_mask'),
            'tr069': item.get('tr069'),
            'tr069_profile': item.get('tr069_profile'),
            'unique_external_id': item.get('unique_external_id'),
            'username': item.get('username'),
            'vlan': item.get('vlan'),
            'voip_ip_address': item.get('voip_ip_address'),
            'voip_ip_cvlan': item.get('voip_ip_cvlan'),
            'voip_ip_default_gateway': item.get('voip_ip_default_gateway'),
            'voip_ip_dns1': item.get('voip_ip_dns1'),
            'voip_ip_dns2': item.get('voip_ip_dns2'),
            'voip_ip_mode': item.get('voip_ip_mode'),
            'voip_ip_service_port': item.get('voip_ip_service_port'),
            'voip_ip_subnet_mask': item.get('voip_ip_subnet_mask'),
            'voip_ip_svlan': item.get('voip_ip_svlan'),
            'voip_ip_tag_transform_mode': item.get('voip_ip_tag_transform_mode'),
            'voip_ip_vlan': item.get('voip_ip_vlan'),
            'wan_mode': item.get('wan_mode'),
            'zone_id': zone_id.id,
            'zone_name': zone_id.name,
        }
        return vals

    @staticmethod
    def _get_default_image():
        path = get_module_resource('smartolt_connector', 'static/src/img', 'placeholder.png')
        with open(path, "rb") as f:
            return base64.b64encode(f.read())

    def action_fetch_onu(self):
        conn = ConnectionSmartoltApi(self.env.company.smartolt_url, self.env.company.smartolt_api_key)
        try:
            params = {
                'olt_id': 2
            }
            resp = conn.get_all_onus_details(params=params)
            if resp['status_code'] != 200:
                raise UserError(_("Error al invocar API: %s - %s") % (resp['status_code'], resp['error']))

            data = resp['data']['response']
            if not isinstance(data, list):
                raise UserError(_("La respuesta de SmartOLT no contiene una lista válida."))
            for item in data:
                record = self.search([('unique_external_id', '=', item.get('unique_external_id'))], limit=1)
                if record:
                    write(self.create_onu_vals(item))
                else:
                    self.create(self.create_onu_vals(item))
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("SmartOLT"),
                    "message": _("%s dispositivos actualizados correctamente. Recargando vista...") % len(data),
                    "type": "success",
                    "sticky": False,
                    "next": {"type": "ir.actions.client", "tag": "reload"}
                }
            }

        except Exception as e:
            raise UserError(_("Error al conectar con SmartOLT: %s") % str(e))

    def action_get_status(self):
        conn = ConnectionSmartoltApi(self.env.company.smartolt_url, self.env.company.smartolt_api_key)
        try:
            resp = conn.get_onu_full_status_info(self.unique_external_id)
            if resp['status_code'] != 200:
                raise UserError(_("Error al invocar API: %s - %s") % (resp['status_code'], resp['error']))

            data = resp['data']['full_status_json']
            self.status_message = data
            self.status_no = 1
        except Exception as e:
            raise UserError(_("Error al conectar con SmartOLT: %s") % str(e))

    def action_show_running_config(self):
        conn = ConnectionSmartoltApi(self.env.company.smartolt_url, self.env.company.smartolt_api_key)
        try:
            resp = conn.get_running_config(self.unique_external_id)
            if resp['status_code'] != 200:
                raise UserError(_("Error al invocar API: %s - %s") % (resp['status_code'], resp['error']))

            data = resp['data']['running_config']
            self.running_config = data
            self.status_no = 2
        except Exception as e:
            raise UserError(_("Error al conectar con SmartOLT: %s") % str(e))

    def _compute_traffic_image_daily(self):
        for rec in self:
            png_bytes = rec._get_traffic_png_from_api('daily')
            rec.traffic_image_daily = base64.b64encode(png_bytes)

    def _get_traffic_png_from_api(self, mode):
        conn = ConnectionSmartoltApi(self.env.company.smartolt_url, self.env.company.smartolt_api_key)
        try:
            resp = conn.get_onu_traffic_graph(self.unique_external_id, mode)
            if resp['status_code'] != 200:
                raise UserError(_("Error al invocar API: %s - %s") % (resp['status_code'], resp['error']))

            data = resp['data']
            return data

        except Exception as e:
            raise UserError(_("Error al conectar con SmartOLT: %s") % str(e))

    def _compute_signal_image_weekly(self):
        for rec in self:
            png_bytes = rec._get_signal_png_from_api('weekly')
            rec.signal_image_weekly = base64.b64encode(png_bytes)

    def _get_signal_png_from_api(self, mode):
        conn = ConnectionSmartoltApi(self.env.company.smartolt_url, self.env.company.smartolt_api_key)
        try:
            resp = conn.get_onu_signal_graph(self.unique_external_id, mode)
            if resp['status_code'] != 200:
                raise UserError(_("Error al invocar API: %s - %s") % (resp['status_code'], resp['error']))

            data = resp['data']
            return data

        except Exception as e:
            raise UserError(_("Error al conectar con SmartOLT: %s") % str(e))

    def _compute_speed_profile(self):
        for rec in self:
            data = rec._get_onu_speed_profiles()
            rec.upload_speed_profile_name = data.get('upload_speed_profile_name')
            rec.download_speed_profile_name = data.get('download_speed_profile_name')

    def _get_onu_speed_profiles(self):
        conn = ConnectionSmartoltApi(self.env.company.smartolt_url, self.env.company.smartolt_api_key)
        try:
            resp = conn.get_onu_speed_profiles(self.sn)
            if resp['status_code'] != 200:
                raise UserError(_("Error al invocar API: %s - %s") % (resp['status_code'], resp['error']))
            data = resp['data']
            return data
        except Exception as e:
            raise UserError(_("Error al conectar con SmartOLT: %s") % str(e))

    def action_reboot(self):
        conn = ConnectionSmartoltApi(self.env.company.smartolt_url, self.env.company.smartolt_api_key)
        try:
            resp = conn.reboot(self.unique_external_id)
            if resp['status_code'] != 200:
                raise UserError(_("Error al invocar API: %s - %s") % (resp['status_code'], resp['error']))
            data = resp['data']['response']
            self.refresh_details(self.unique_external_id)
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("SmartOLT"),
                    "message": data,
                    "type": "success",
                    "sticky": False,
                    "next": {"type": "ir.actions.client", "tag": "reload"}
                }
            }
        except Exception as e:
            raise UserError(_("Error al conectar con SmartOLT: %s") % str(e))

    def action_resync_config(self):
        conn = ConnectionSmartoltApi(self.env.company.smartolt_url, self.env.company.smartolt_api_key)
        try:
            resp = conn.resync_config(self.unique_external_id)
            if resp['status_code'] != 200:
                raise UserError(_("Error al invocar API: %s - %s") % (resp['status_code'], resp['error']))
            data = resp['data']['response']
            self.refresh_details(self.unique_external_id)
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("SmartOLT"),
                    "message": data,
                    "type": "success",
                    "sticky": False,
                    "next": {"type": "ir.actions.client", "tag": "reload"}
                }
            }
        except Exception as e:
            raise UserError(_("Error al conectar con SmartOLT: %s") % str(e))


    def action_restore_defaults(self):
        conn = ConnectionSmartoltApi(self.env.company.smartolt_url, self.env.company.smartolt_api_key)
        try:
            resp = conn.restore_factory_defaults(self.unique_external_id)
            if resp['status_code'] != 200:
                raise UserError(_("Error al invocar API: %s - %s") % (resp['status_code'], resp['error']))
            data = resp['data']['response']
            self.refresh_details(self.unique_external_id)
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("SmartOLT"),
                    "message": data,
                    "type": "success",
                    "sticky": False,
                    "next": {"type": "ir.actions.client", "tag": "reload"}
                }
            }
        except Exception as e:
            raise UserError(_("Error al conectar con SmartOLT: %s") % str(e))


    def action_disable_onu(self):
        conn = ConnectionSmartoltApi(self.env.company.smartolt_url, self.env.company.smartolt_api_key)
        try:
            resp = conn.disable_onu(self.unique_external_id)
            if resp['status_code'] != 200:
                raise UserError(_("Error al invocar API: %s - %s") % (resp['status_code'], resp['error']))
            data = resp['data']['response']
            self.refresh_details(self.unique_external_id)
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("SmartOLT"),
                    "message": data,
                    "type": "success",
                    "sticky": False,
                    "next": {"type": "ir.actions.client", "tag": "reload"}
                }
            }
        except Exception as e:
            raise UserError(_("Error al conectar con SmartOLT: %s") % str(e))

    def action_enable_onu(self):
        conn = ConnectionSmartoltApi(self.env.company.smartolt_url, self.env.company.smartolt_api_key)
        try:
            resp = conn.enable_onu(self.unique_external_id)
            if resp['status_code'] != 200:
                raise UserError(_("Error al invocar API: %s - %s") % (resp['status_code'], resp['error']))
            data = resp['data']['response']
            self.refresh_details(self.unique_external_id)
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("SmartOLT"),
                    "message": data,
                    "type": "success",
                    "sticky": False,
                    "next": {"type": "ir.actions.client", "tag": "reload"}
                }
            }
        except Exception as e:
            raise UserError(_("Error al conectar con SmartOLT: %s") % str(e))

    def action_refresh_onu(self):
       self.refresh_details(self.unique_external_id)
       return {
           "type": "ir.actions.client",
           "tag": "display_notification",
           "params": {
               "title": _("SmartOLT"),
               "message": 'Detalles actualizados',
               "type": "success",
               "sticky": False,
               "next": {"type": "ir.actions.client", "tag": "reload"}
           }
       }

    def action_delete_onu(self):
        conn = ConnectionSmartoltApi(self.env.company.smartolt_url, self.env.company.smartolt_api_key)
        try:
            resp = conn.delete_onu(self.unique_external_id)
            if resp['status_code'] != 200:
                raise UserError(_("Error al invocar API: %s - %s") % (resp['status_code'], resp['error']))
            data = resp['data']['response']
            self.unlink()
            action=  self.env.ref('smartolt_connector.action_smartolt_onu').read()[0]
            action['menu_id'] = self.env.ref('smartolt_connector.menu_smartolt_configured').id
            return action
        except Exception as e:
            raise UserError(_("Error al conectar con SmartOLT: %s") % str(e))


