# -*- coding: utf-8 -*-
from odoo import models, fields, _
from odoo.addons.smartolt_connector.models.connection import ConnectionSmartoltApi
from odoo.exceptions import UserError

class SmartOLTVlan(models.Model):
    _name = "smartolt.vlan"
    _description = "VLAN"

    name = fields.Char("Description", required=True)
    external_id = fields.Integer("External ID", index=True)
    vlan = fields.Integer("VLAN")
    scope = fields.Selection([
        ("internet", "Internet"),
        ("mgmt/voip", "Management/VoIP"),
        ("iptv", "IPTV"),
        ("lan_to_lan", "LAN to LAN"),
    ], string="Scope")
    olt_id = fields.Many2one("smartolt.olt", string="OLT" )
    # onu_ids = fields.One2many("smartolt.onu", "vlan_id", string="ONUs")

    def import_from_array(self, data_list, olt_id):
        for item in data_list:
            vals = {
                'external_id': item.get('id'),
                'vlan': item.get('vlan'),
                'name': item.get('description'),
                'scope': item.get('scope'),
                'olt_id': olt_id,
            }
            existing = self.search([('external_id', '=', item.get('id'))], limit=1)
            if existing:
                existing.write(vals)
            else:
                self.create(vals)

    def action_fetch_vlan(self):
        conn = ConnectionSmartoltApi(self.env.company.smartolt_url, self.env.company.smartolt_api_key)
        try:
            olt_ids = self.env['smartolt.olt'].search([], limit=1)
            for olt in olt_ids:
                resp = conn.get_vlans(olt.external_id)
                if resp['status_code'] != 200:
                    raise UserError(_("Error al invocar API: %s - %s") % (resp['status_code'], resp['error']))

                data = resp['data']['response']
                if not isinstance(data, list):
                    raise UserError(_("La respuesta de SmartOLT no contiene una lista válida."))
                self.import_from_array(data, olt.id)
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("SmartOLT"),
                    "message": _("VLAns actualizados correctamente. Recargando vista..."),
                    "type": "success",
                    "sticky": False,
                    "next": {"type": "ir.actions.client", "tag": "reload"}
                }
            }

        except Exception as e:
            raise UserError(_("Error al conectar con SmartOLT: %s") % str(e))
