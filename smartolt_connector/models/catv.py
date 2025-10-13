# -*- coding: utf-8 -*-
from odoo import models, fields, _
from odoo.addons.smartolt_connector.models.connection import ConnectionSmartoltApi
from odoo.exceptions import UserError

class SmartOLTCatv(models.Model):
    _name = "smartolt.catv"
    _description = "CATV"

    name = fields.Char()
    olt_id = fields.Many2one("smartolt.olt", string="OLT" )
    onu_id = fields.Many2one("smartolt.onu", string="ONU" )
    state = fields.Selection([("enabled", "Habilitado"), ("disabled", "Deshabilitado")], default="disabled")
    rf_power = fields.Float("RF (dBmV)")
    last_sync = fields.Datetime("Última Sync")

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

    def action_fetch_catv(self):
        conn = ConnectionSmartoltApi(self.env.company.smartolt_url, self.env.company.smartolt_api_key)
        try:
            resp = conn.get_billing_detail()
            if resp['status_code'] != 200:
                raise UserError(_("Error al invocar API: %s - %s") % (resp['status_code'], resp['error']))

            data = resp['data']['response']
            if not isinstance(data, list):
                raise UserError(_("La respuesta de SmartOLT no contiene una lista válida."))

            self.import_from_array(data)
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
