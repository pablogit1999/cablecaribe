# -*- coding: utf-8 -*-
from odoo import models, fields, _
from odoo.addons.smartolt_connector.models.connection import ConnectionSmartoltApi
from odoo.exceptions import UserError

class SmartOLTSpeedProfile(models.Model):
    _name = "smartolt.speed_profile"
    _description = "Perfil de Velocidad"

    name = fields.Char(required=True)
    external_id = fields.Char("ID SmartOLT", index=True)
    speed = fields.Integer("Velocidad (Mbps)")
    direction = fields.Char("Dirección")
    type = fields.Char("Tipo")

    def import_from_array(self, data_list):
        for item in data_list:
            vals = {
                'external_id': item.get('id'),
                'name': item.get('name'),
                'speed': item.get('speed'),
                'direction': item.get('direction'),
                'type': item.get('type'),
            }
            existing = self.search([('external_id', '=', item.get('id'))], limit=1)
            if existing:
                existing.write(vals)
            else:
                self.create(vals)

    def action_fetch_speed_profile(self):
        conn = ConnectionSmartoltApi(self.env.company.smartolt_url, self.env.company.smartolt_api_key)
        try:
            resp = conn.get_speed_profiles()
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
