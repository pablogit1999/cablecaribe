# -*- coding: utf-8 -*-
from odoo import models, fields, _
from odoo.addons.smartolt_connector.models.connection import ConnectionSmartoltApi
from odoo.exceptions import UserError

class SmartOLTBilling(models.Model):
    _name = "smartolt.billing"
    _description = "Detalle de Facturación ONU"

    onu_id = fields.Many2one("smartolt.onu", string="ONU" )
    last_payment_date = fields.Date("Último Pago")
    plan_name = fields.Char("Plan")
    amount_due = fields.Float("Monto Pendiente")
    status = fields.Selection([("active", "Activo"), ("suspended", "Suspendido"), ("cutoff", "Cortado")],
                              default="active")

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

    def action_fetch_billing(self):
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
