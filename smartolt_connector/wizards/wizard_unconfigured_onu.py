# -*- coding: utf-8 -*-
from odoo import models, fields, _
from odoo.addons.smartolt_connector.models.connection import ConnectionSmartoltApi
from odoo.exceptions import UserError


class WizardUnconfiguredOnu(models.TransientModel):
    _name = 'wizard.unconfigured.onu'
    _description = "Buscar ONUs no configuradas"

    olt_id = fields.Many2one('smartolt.olt', string="OLT: ", required=True)
    pon_id = fields.Many2one('smartolt.pon.port', string="PON Port: ", domain="[('olt_id','=',olt_id)]")
    onu_result_ids = fields.One2many('wizard.unconfigured.onu.result', 'wizard_id', string="Resultados")
    display_name = fields.Char(string="Nombre", compute="_compute_display_name")

    def _compute_display_name(self):
        for rec in self:
            rec.display_name = "Buscar ONUs"

    def action_fetch_onus(self):
        """Invoca el endpoint de SmartOLT y carga los resultados"""
        self.ensure_one()
        if not self.olt_id.external_id:
            raise UserError(_("El OLT seleccionado no tiene external_id configurado."))

        conn = ConnectionSmartoltApi(self.env.company.smartolt_url, self.env.company.smartolt_api_key)

        try:
            resp = conn.unconfigured_onus_for_olt(self.olt_id.external_id)
            if resp['status_code'] != 200:
                raise UserError(_("Error API: %s - %s") % (resp.status_code, resp.text))

            data = resp['data']['response']
            if not isinstance(data, list):
                raise UserError(_("La respuesta de SmartOLT no contiene una lista válida."))

            # limpiar resultados previos
            self.onu_result_ids.unlink()

            results = []
            for item in data:
                if self.pon_id and str(item.get('port')) != str(self.pon_id.pon_port):
                    continue  # si seleccionó un PON, filtrar

                results.append((0, 0, {
                    'pon_type': item.get('pon_type'),
                    'board': item.get('board'),
                    'port': item.get('port'),
                    'onu': item.get('onu'),
                    'sn': item.get('sn'),
                    'onu_type_name': item.get('onu_type_name'),
                    'onu_type_id': item.get('onu_type_id'),
                    'olt_id': item.get('olt_id'),
                }))

            if results:
                self.onu_result_ids = results
            else:
                raise UserError(_("No se encontraron ONUs para el OLT/PON seleccionado."))

        except Exception as e:
            raise UserError(_("Error al conectar con SmartOLT: %s") % str(e))


class WizardUnconfiguredOnuResult(models.TransientModel):
    _name = 'wizard.unconfigured.onu.result'
    _description = "Resultados ONUs no configuradas"

    wizard_id = fields.Many2one('wizard.unconfigured.onu')
    pon_type = fields.Char("PON Type")
    board = fields.Char("Board")
    port = fields.Char("Port")
    onu = fields.Char("ONU")
    sn = fields.Char("Serial Number")
    onu_type_name = fields.Char("ONU Type Name")
    onu_type_id = fields.Char("ONU Type ID")
    olt_id = fields.Char("OLT ID")

    # --- Acciones de fila ---
    def action_view(self):
        """Acción para ver detalle (ejemplo: notificación)"""
        for rec in self:
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": "View ONU",
                    "message": f"ONU SN: {rec.sn} - Tipo: {rec.onu_type_name}",
                    "type": "info",
                }
            }

    def action_resync_config(self):
        """Acción para resync de ONU (ejemplo: llamada API futura)"""
        for rec in self:
            # Aquí puedes invocar un endpoint SmartOLT si corresponde
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": "Resync",
                    "message": f"ONU SN {rec.sn} enviada a resync.",
                    "type": "success",
                }
            }

    def action_authorize(self):
        conn = ConnectionSmartoltApi(self.env.company.smartolt_url, self.env.company.smartolt_api_key)

        try:
            response = conn.action_authorize_onu(onu_id=self, zone='SAN')
            state = response['state']
        except Exception as e:
            raise ValueError(f"Error al invocar API SmartOLT: {str(e)}")

        # Retornar notificación en Odoo
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': "SmartOLT",
                'message': f"ONU autorizada correctamente: {state}",
                'sticky': False,
            }
        }
