# -*- coding: utf-8 -*-
from odoo import models, fields, _
from odoo.addons.smartolt_connector.models.connection import ConnectionSmartoltApi
from odoo.exceptions import UserError

class SmartOLTOdb(models.Model):
    _name = "smartolt.odb"
    _description = "Optical Distribution Box"

    name = fields.Char(required=True)
    external_id = fields.Char("ID", index=True)
    latitude = fields.Float("Latitude")
    longitude = fields.Float("Longitude")
    zone_id = fields.Many2one("smartolt.zone", string="Zone" )
    pon_id = fields.Many2one("smartolt.pon.port", string="PON")
    # onu_ids = fields.One2many("smartolt.onu", "odb_id", string="ONUs")

    def import_from_array(self, data_list, zone_id=None):
        """
        Crea o actualiza registros de OLT desde un arreglo de diccionarios.
        """
        for item in data_list:
            vals = {
                'external_id': item.get('id'),
                'name': item.get('name'),
                'longitude': item.get('longitude'),
                'latitude': item.get('latitude'),
                'zone_id': zone_id,
            }
            existing = self.search([('external_id', '=', item.get('id'))], limit=1)
            if existing:
                existing.write(vals)
            else:
                self.create(vals)

    def action_fetch_odb(self):
        conn = ConnectionSmartoltApi(self.env.company.smartolt_url, self.env.company.smartolt_api_key)
        try:
            zone_ids = self.env['smartolt.zone'].search([], limit=1)
            for zone in zone_ids:
                resp = conn.get_odbs(zone.external_id)
                if resp['status_code'] != 200:
                    raise UserError(_("Error al invocar API: %s - %s") % (resp['status_code'], resp['error']))

                data = resp['data']['response']
                if not isinstance(data, list):
                    raise UserError(_("La respuesta de SmartOLT no contiene una lista válida."))

                self.import_from_array(data, zone.id)
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("SmartOLT"),
                    "message": _("ODBs actualizados correctamente. Recargando vista..."),
                    "type": "success",
                    "sticky": False,
                    "next": {"type": "ir.actions.client", "tag": "reload"}
                }
            }

        except Exception as e:
            raise UserError(_("Error al conectar con SmartOLT: %s") % str(e))
