# -*- coding: utf-8 -*-
from odoo import models, fields, _
from odoo.addons.smartolt_connector.models.connection import ConnectionSmartoltApi
from odoo.exceptions import UserError

class SmartOLTOltCard(models.Model):
    _name = "smartolt.card"
    _description = "Tarjeta OLT"

    name = fields.Char(required=True)
    slot = fields.Integer("Slot Number", required=True)
    type = fields.Char("Type")
    role = fields.Selection([
        ("Main", "Main"),
        ("Standby", "Standby"),
    ], string="Role", default="Main")
    real_type = fields.Char("Real Type")
    ports = fields.Integer("Number of Ports")
    software_version = fields.Char("Software Version")
    status = fields.Selection([
        ("Online", "Online"),
        ("Offline", "Offline"),
        ("Unknown", "Unknown"),
    ], string="Status")
    info_updated = fields.Datetime("Info Updated")
    olt_id = fields.Many2one("smartolt.olt", string="OLT" )
    # pon_ids = fields.One2many("smartolt.pon.port", "card_id", string="PON Ports")

    def import_from_array(self, data_list, olt_id=None, olt_name=''):
        """
        Crea o actualiza registros de OLT desde un arreglo de diccionarios.
        """
        for item in data_list:
            vals = {
                'slot': item.get('slot'),
                'name': f"{olt_name}-{item.get('slot')}",
                'role': item.get('role'),
                'type': item.get('type'),
                'real_type': item.get('real_type'),
                'ports': item.get('ports'),
                'software_version': item.get('software_version'),
                'status': item.get('status'),
                'info_updated': item.get('info_updated'),
                'olt_id': olt_id,
            }
            existing = self.search([('slot', '=', item.get('slot'))], limit=1)
            if existing:
                existing.write(vals)
            else:
                self.create(vals)

    def action_fetch_card(self):
        conn = ConnectionSmartoltApi(self.env.company.smartolt_url, self.env.company.smartolt_api_key)
        try:
            olt_ids = self.env['smartolt.olt'].search([], limit=1)
            for olt in olt_ids:
                resp = conn.get_olt_cards(olt.external_id)
                if resp['status_code'] != 200:
                    raise UserError(_("Error al invocar API: %s - %s") % (resp['status_code'], resp['error']))

                data = resp['data']['response']
                if not isinstance(data, list):
                    raise UserError(_("La respuesta de SmartOLT no contiene una lista válida."))

                self.import_from_array(data, olt.id, olt.name)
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
