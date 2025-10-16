# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.addons.smartolt_connector.models.connection import ConnectionSmartoltApi
from odoo.exceptions import UserError


class SmartOLT(models.Model):
    _name = 'smartolt.olt'
    _description = 'OLT Device'
    _rec_name = 'name'

    external_id = fields.Char(string='External ID')
    name = fields.Char(string='Nombre', required=True)
    olt_hardware_version = fields.Char(string='Hardware Version')
    ip = fields.Char(string='Dirección IP')
    telnet_port = fields.Char(string='Puerto Telnet')
    snmp_port = fields.Char(string='Puerto SNMP')
    pon_port_ids = fields.One2many(
        'smartolt.pon.port', 'olt_id', string="PON Ports"
    )
    card_ids = fields.One2many("smartolt.card", "olt_id", string="Cards")
    uplink_ids = fields.One2many("smartolt.uplink", "olt_id", string="Uplinks")
    image = fields.Binary("Imagen")
    image_url = fields.Char("Imagen URL", compute="_compute_image_url", store=True)

    _sql_constraints = [
        ('unique_external_id', 'unique(external_id)', 'El ID externo debe ser único')
    ]

    @staticmethod
    def _get_default_image():
        path = get_module_resource('smartolt_connector', 'static/src/img', 'ZTE-C300.png')
        with open(path, "rb") as f:
            return base64.b64encode(f.read())

    @api.depends('image')
    def _compute_image_url(self):
        for record in self:
            if record.image:
                # URL estándar de Odoo para acceder a binarios
                record.image_url = f"/web/image/{record._name}/{record.id}/image"
            else:
                record.image_url = "/web/static/img/ZTE-C300.png"

    def import_from_array(self, data_list):
        """
        Crea o actualiza registros de OLT desde un arreglo de diccionarios.
        """
        for item in data_list:
            vals = {
                'external_id': item.get('id'),
                'name': item.get('name'),
                'olt_hardware_version': item.get('olt_hardware_version'),
                'ip': item.get('ip'),
                'telnet_port': item.get('telnet_port'),
                'snmp_port': item.get('snmp_port'),
            }
            existing = self.search([('external_id', '=', item.get('id'))], limit=1)
            if existing:
                existing.write(vals)
            else:
                self.create(vals)

    def action_fetch_olts(self):
        conn = ConnectionSmartoltApi(self.env.company.smartolt_url, self.env.company.smartolt_api_key)
        try:
            resp = conn.get_olts()
            if resp['status_code'] != 200:
                raise UserError(_("Error al invocar API: %s - %s") % (resp['status_code'], resp['error']))
            data = resp['data']['response']
            if not isinstance(data, list):
                raise UserError(_("La respuesta de SmartOLT no contiene una lista válida."))
            self.import_from_array(data)
        except Exception as e:
            raise UserError(_("Error al conectar con SmartOLT: %s") % str(e))

    def action_sync_olts(self):
        self.action_fetch_olts()
        self.env['smartolt.pon.port'].action_fetch_pon_port()
        self.env['smartolt.card'].action_fetch_card()
        self.env['smartolt.uplink'].action_fetch_uplink()
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("SmartOLT"),
                "message": _("Dispositivos actualizados correctamente. Recargando vista..."),
                "type": "success",
                "sticky": False,
                "next": {"type": "ir.actions.client", "tag": "reload"}
            }
        }




