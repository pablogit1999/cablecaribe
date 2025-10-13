# -*- coding: utf-8 -*-
from odoo import models, fields, _
from odoo.addons.smartolt_connector.models.connection import ConnectionSmartoltApi
from odoo.exceptions import UserError


class SmartOLTUplink(models.Model):
    _name = "smartolt.uplink"
    _description = "Uplink Port"

    name = fields.Char("Interface Name", required=True)
    description = fields.Char("Description")
    admin_status = fields.Char( string="Admin Status")
    status = fields.Char("Status")
    mode = fields.Char(string="Mode")
    mtu = fields.Integer("MTU")
    negotiation_auto = fields.Char("Negotiation / Speed")
    pvid = fields.Char("PVID")
    vlan_tag = fields.Char("VLAN Tag(s)")
    type = fields.Char("Type")  # Ej: Fiber, Copper
    wavelength = fields.Char("Wavelength (nm)")
    temperature = fields.Char("Temperature")
    olt_id = fields.Many2one("smartolt.olt", string="OLT" )

    def import_from_array(self, data_list, olt_id=None):
        for item in data_list:
            vals = {
                'name': item.get('name'),
                'description': item.get('description'),
                'admin_status': item.get('admin_status'),
                'status': item.get('status'),
                'mode': item.get('mode'),
                'mtu': item.get('mtu'),
                'negotiation_auto': item.get('negotiation_auto'),
                'pvid': item.get('pvid'),
                'vlan_tag': item.get('vlan_tag'),
                'type': item.get('type'),
                'wavelength': item.get('wavelength'),
                'temperature': item.get('temperature'),
                'olt_id': olt_id,
            }
            existing = self.search([('name', '=', item.get('name'))], limit=1)
            if existing:
                existing.write(vals)
            else:
                self.create(vals)

    def action_fetch_uplink(self):
        conn = ConnectionSmartoltApi(self.env.company.smartolt_url, self.env.company.smartolt_api_key)
        try:
            olt_ids = self.env['smartolt.olt'].search([], limit=1)
            for olt in olt_ids:
                resp = conn.get_olt_uplink(olt.external_id)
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
                    "message": _("%s dispositivos actualizados correctamente. Recargando vista...") % len(data),
                    "type": "success",
                    "sticky": False,
                    "next": {"type": "ir.actions.client", "tag": "reload"}
                }
            }

        except Exception as e:
            raise UserError(_("Error al conectar con SmartOLT: %s") % str(e))
