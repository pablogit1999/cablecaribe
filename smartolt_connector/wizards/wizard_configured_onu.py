# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.addons.smartolt_connector.models.connection import ConnectionSmartoltApi
from odoo.exceptions import UserError


class WizardConfiguredOnu(models.TransientModel):
    _name = 'wizard.configured.onu'
    _description = "Buscar ONUs Configuradas"

    sn = fields.Char(
        string='Search',
        required=False)
    olt_id = fields.Many2one('smartolt.olt', string="OLT", required=False)
    board = fields.Char(string="Board")
    port = fields.Char(string="Port")
    zone = fields.Char(string="Zone")
    display_name = fields.Char(string="Nombre", compute="_compute_display_name")

    def _compute_display_name(self):
        for rec in self:
            rec.display_name = "Buscar ONUs"

    def action_fetch_onus(self):
        """Invoca el endpoint SmartOLT y carga ONUs configuradas"""
        self.ensure_one()
        if self.olt_id and not self.olt_id.external_id:
            raise UserError(_("El OLT seleccionado no tiene external_id configurado."))

        conn = ConnectionSmartoltApi(self.env.company.smartolt_url, self.env.company.smartolt_api_key)

        try:
            if self.sn:
                resp = conn.get_onu_status(self.sn)
            else:
                resp = conn.get_onus_statuses()

            if resp['status_code'] != 200:
                raise UserError(_("Error API: %s - %s") % (resp['status_code'], resp['error']))

            data = resp['data']['response']
            if not isinstance(data, list):
                raise UserError(_("La respuesta de SmartOLT no contiene una lista válida."))

            # limpiar resultados previos
            self.onu_result_ids.unlink()

            results = []
            for item in data:
                results.append((0, 0, {
                    'board': item.get('board'),
                    'port': item.get('port'),
                    'onu': item.get('onu'),
                    'sn': item.get('sn'),
                    'status': item.get('status'),
                    'last_status_change': item.get('last_status_change'),
                    'odb_id': item.get('odb_id'),
                    'olt_id_value': item.get('olt_id'),
                    'unique_external_id': item.get('unique_external_id'),
                    'zone_id': item.get('zone_id'),
                }))

            if results:
                self.env['smartolt.onu'].import_from_array(results)
            else:
                raise UserError(_("No se encontraron ONUs configuradas para el filtro seleccionado."))

        except Exception as e:
            raise UserError(_("Error al conectar con SmartOLT: %s") % str(e))

