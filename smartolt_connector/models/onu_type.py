# models/onu_type.py
from odoo import models, fields, api, _
from odoo.addons.smartolt_connector.models.connection import ConnectionSmartoltApi
from odoo.exceptions import UserError


class SmartOLTOnuType(models.Model):
    _name = 'smartolt.onu.type'
    _description = 'SmartOLT ONU Type'

    external_id = fields.Char("External ID", index=True)
    name = fields.Char("Name")
    pon_type = fields.Selection([
        ('gpon', 'GPON'),
        ('epon', 'EPON')
    ], string="PON Type")
    capability = fields.Char("Capability")
    ethernet_ports = fields.Integer("Ethernet Ports")
    wifi_ports = fields.Integer("WiFi Ports")
    voip_ports = fields.Integer("VoIP Ports")
    catv = fields.Boolean("CATV")
    allow_custom_profiles = fields.Boolean("Allow Custom Profiles")

    _sql_constraints = [
        ('uniq_external_id', 'unique(external_id)', 'Each ONU type must be unique by external_id')
    ]

    def action_fetch_onu_types(self):
        """Sincronizar tipos de ONU desde SmartOLT"""
        conn = ConnectionSmartoltApi(self.env.company.smartolt_url, self.env.company.smartolt_api_key)
        try:
            resp = conn.get_onu_types()
            if resp['status_code'] != 200:
                raise UserError(_("Error al invocar API: %s - %s") % (resp['status_code'], resp['error']))

            data = resp['data']['response']
            if not isinstance(data, list):
                raise UserError(_("La respuesta de SmartOLT no contiene una lista válida."))

            self.create_or_update_onu_type(data)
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
            raise UserError(f"Error al obtener tipos de ONU: {str(e)}")

    @api.model
    def create_or_update_onu_type(self, data):
        """Crear o actualizar el tipo de ONU"""
        for record in data:
            vals = {
                "name": record.get("name"),
                "pon_type": record.get("pon_type"),
                "capability": record.get("capability"),
                "ethernet_ports": int(record.get("ethernet_ports", 0)),
                "wifi_ports": int(record.get("wifi_ports", 0)),
                "voip_ports": int(record.get("voip_ports", 0)),
                "catv": record.get("catv") == "1",
                "allow_custom_profiles": record.get("allow_custom_profiles") == "1",
            }
            existing = self.search([("external_id", "=", record.get("id"))], limit=1)
            if existing:
                existing.write(vals)
            else:
                vals["external_id"] = record.get("id")
                self.create(vals)
