import json

from odoo import fields, models
from odoo.addons.smartolt_connector.models.connection import ConnectionSmartoltApi


class SmartoltTestWizard(models.TransientModel):
    _name = 'smartolt.test.wizard'
    _description = 'Pruebas SmartOLT'

    token = fields.Char(string='Token')
    url = fields.Char(string='URL')
    olt_id = fields.Integer(string='OLT ID')
    zone_id = fields.Integer(string='Zone ID')
    external_id = fields.Char(string='ONU External ID', default='RQJTMAP42767')
    serial = fields.Char(string='ONU SN')
    authorize = fields.Boolean(string='Authorize')
    payload_authorize = fields.Text(
        string='Payload Authorize',
        default="""{
            'olt_id': '1',
            'pon_type': 'gpon',
            'board': '2',
            'port': '3',
            'sn': 'RQJTMAP42767',
            'vlan': '100',
            'onu_type': 'ZTE-F660V6.0',
            'zone': 'City Centre',
            'odb': 'Splitter325',
            'name': 'John Doe',
            'address_or_comment': 'Avenue 9',
            'onu_mode': 'Routing',
            'onu_external_id': 'test2'
        }"""
    )
    message = fields.Text()

    def _return_wizard(self):
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
        }

    def _get_api_client(self):
        """Devuelve una instancia del cliente API con los datos del wizard."""
        self.ensure_one()
        return ConnectionSmartoltApi(self.url, self.token)

    def action_get_data(self):
        """Carga datos desde la compañía y los muestra (útil para debug)."""
        self.ensure_one()
        data = self.env.company.get_smartolt_token()
        self.token = data['api_key']
        self.url = data['url']
        self.message = json.dumps(data, indent=2, ensure_ascii=False)
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
        }

    def action_get_olts(self):
        """Consulta OLTs registradas en SmartOLT."""
        self.ensure_one()
        conn = self._get_api_client()
        self.message = ''
        try:
            json_data = conn.get_olts()
            if json_data.get('status') and json_data.get('response_code') == 'success':
                self.message = json.dumps(json_data['data']['response'], indent=2, ensure_ascii=False)
            else:
                self.message = json.dumps(json_data, indent=2, ensure_ascii=False)
        except Exception as e:
            self.message = f"Ocurrió un error: {str(e)}"
        return self._return_wizard()

    def action_get_types(self):
        """Consulta ONUs Types registradas en SmartOLT."""
        self.ensure_one()
        conn = self._get_api_client()
        self.message = ''
        try:
            json_data = conn.get_onu_types()
            if json_data.get('status') and json_data.get('response_code') == 'success':
                self.message = json.dumps(json_data['data']['response'], indent=2, ensure_ascii=False)
            else:
                self.message = json.dumps(json_data, indent=2, ensure_ascii=False)
        except Exception as e:
            self.message = f"Ocurrió un error: {str(e)}"
        return self._return_wizard()

    def action_get_zones(self):
        """Consulta Zones registradas en SmartOLT."""
        self.ensure_one()
        conn = self._get_api_client()
        self.message = ''
        try:
            json_data = conn.get_zone_list()
            if json_data.get('status') and json_data.get('response_code') == 'success':
                self.message = json.dumps(json_data['data']['response'], indent=2, ensure_ascii=False)
            else:
                self.message = json.dumps(json_data, indent=2, ensure_ascii=False)
        except Exception as e:
            self.message = f"Ocurrió un error: {str(e)}"
        return self._return_wizard()

    def action_get_odbs(self):
        """Consulta ODBS registradas en SmartOLT."""
        self.ensure_one()
        conn = self._get_api_client()
        self.message = ''
        try:
            json_data = conn.get_odbs(self.zone_id)
            if json_data.get('status') and json_data.get('response_code') == 'success':
                self.message = json.dumps(json_data['data']['response'], indent=2, ensure_ascii=False)
            else:
                self.message = json.dumps(json_data, indent=2, ensure_ascii=False)
        except Exception as e:
            self.message = f"Ocurrió un error: {str(e)}"
        return self._return_wizard()

    def action_get_profiles(self):
        """Consulta Profiles registradas en SmartOLT."""
        self.ensure_one()
        conn = self._get_api_client()
        self.message = ''
        try:
            json_data = conn.get_speed_profiles()
            if json_data.get('status') and json_data.get('response_code') == 'success':
                self.message = json.dumps(json_data['data']['response'], indent=2, ensure_ascii=False)
            else:
                self.message = json.dumps(json_data, indent=2, ensure_ascii=False)
        except Exception as e:
            self.message = f"Ocurrió un error: {str(e)}"
        return self._return_wizard()

    def action_get_vlans(self):
        """Consulta VLANs registradas en SmartOLT."""
        self.ensure_one()
        conn = self._get_api_client()
        self.message = ''
        try:
            json_data = conn.get_vlans(self.olt_id)
            if json_data.get('status') and json_data.get('response_code') == 'success':
                self.message = json.dumps(json_data['data']['response'], indent=2, ensure_ascii=False)
            else:
                self.message = json.dumps(json_data, indent=2, ensure_ascii=False)
        except Exception as e:
            self.message = f"Ocurrió un error: {str(e)}"
        return self._return_wizard()

    def action_get_billing(self):
        """Consulta BILLING registradas en SmartOLT."""
        self.ensure_one()
        conn = self._get_api_client()
        self.message = ''
        try:
            json_data = conn.get_billing_details()
            if json_data.get('status') and json_data.get('response_code') == 'success':
                self.message = json.dumps(json_data['data']['response'], indent=2, ensure_ascii=False)
            else:
                self.message = json.dumps(json_data, indent=2, ensure_ascii=False)
        except Exception as e:
            self.message = f"Ocurrió un error: {str(e)}"
        return self._return_wizard()

    def action_get_unconfigured_onus(self):
        """Consulta Unconfigured ONUs registradas en SmartOLT."""
        self.ensure_one()
        conn = self._get_api_client()
        self.message = ''
        try:
            json_data = conn.unconfigured_onus()
            if json_data.get('status') and json_data.get('response_code') == 'success':
                self.message = json.dumps(json_data['data']['response'], indent=2, ensure_ascii=False)
            else:
                self.message = json.dumps(json_data, indent=2, ensure_ascii=False)
        except Exception as e:
            self.message = f"Ocurrió un error: {str(e)}"
        return self._return_wizard()

    def action_get_unconfigured_onus_olt(self):
        """Consulta Unconfigured ONUs por OLT ID registradas en SmartOLT."""
        self.ensure_one()
        conn = self._get_api_client()
        self.message = ''
        try:
            json_data = conn.unconfigured_onus_for_olt(self.olt_id, )
            if json_data.get('status') and json_data.get('response_code') == 'success':
                self.message = json.dumps(json_data['data']['response'], indent=2, ensure_ascii=False)
            else:
                self.message = json.dumps(json_data, indent=2, ensure_ascii=False)
        except Exception as e:
            self.message = f"Ocurrió un error: {str(e)}"
        return self._return_wizard()

    def action_get_all_onu_status(self):
        """Consulta All ONUs statuses registradas en SmartOLT."""
        self.ensure_one()
        conn = self._get_api_client()
        self.message = ''
        try:
            json_data = conn.get_onus_statuses()
            if json_data.get('status') and json_data.get('response_code') == 'success':
                self.message = json.dumps(json_data['data']['response'], indent=2, ensure_ascii=False)
            else:
                self.message = json.dumps(json_data, indent=2, ensure_ascii=False)
        except Exception as e:
            self.message = f"Ocurrió un error: {str(e)}"
        return self._return_wizard()

    def action_get_onu_status(self):
        """Consulta el estado de una ONU con base en su External ID."""
        self.ensure_one()
        conn = self._get_api_client()
        self.message = ''
        try:
            json_data = conn.get_onu_status(self.external_id)
            if json_data.get('status') and json_data.get('response_code') == 'success':
                self.message = json.dumps(json_data['data']['onu_status'], indent=2, ensure_ascii=False)
            else:
                self.message = json.dumps(json_data, indent=2, ensure_ascii=False)
        except Exception as e:
            self.message = f"Ocurrió un error: {str(e)}"
        return self._return_wizard()

    def action_get_onu_details(self):
        """Consulta el detalle de una ONU con base en su External ID."""
        self.ensure_one()
        self.message = ''
        try:
            json_data = self._get_api_client().get_onu_details(self.external_id)
            if json_data.get('status') and json_data.get('response_code') == 'success':
                self.message = json.dumps(json_data['data']['onu_details'], indent=2, ensure_ascii=False)
            else:
                self.message = json.dumps(json_data, indent=2, ensure_ascii=False)
        except Exception as e:
            self.message = f"Ocurrió un error: {str(e)}"
        return self._return_wizard()

    def action_get_onu_details_sn(self):
        """Consulta el detalle de una ONU con base en su Serial."""
        self.ensure_one()
        conn = self._get_api_client()
        self.message = ''
        try:
            json_data = conn.get_onus_details_by_sn(self.serial)
            if json_data.get('status') and json_data.get('response_code') == 'success':
                self.message = json.dumps(json_data['data']['onus'], indent=2, ensure_ascii=False)
            else:
                self.message = json.dumps(json_data, indent=2, ensure_ascii=False)
        except Exception as e:
            self.message = f"Ocurrió un error: {str(e)}"
        return self._return_wizard()

    def action_enable_onu(self):
        """Habilita ONU con base a su External ID."""
        self.ensure_one()
        conn = self._get_api_client()
        self.message = ''
        try:
            json_data = conn.enable_onu(self.external_id)
            if json_data.get('status') and json_data.get('response_code') == 'success':
                self.message = json.dumps(json_data['data']['response'], indent=2, ensure_ascii=False)
            else:
                self.message = json.dumps(json_data, indent=2, ensure_ascii=False)
        except Exception as e:
            self.message = f"Ocurrió un error: {str(e)}"
        return self._return_wizard()

    def action_disable_onu(self):
        """Habilita ONU con base a su External ID."""
        self.ensure_one()
        conn = self._get_api_client()
        self.message = ''
        try:
            json_data = conn.disable_onu(self.external_id)
            if json_data.get('status') and json_data.get('response_code') == 'success':
                self.message = json.dumps(json_data['data']['response'], indent=2, ensure_ascii=False)
            else:
                self.message = json.dumps(json_data, indent=2, ensure_ascii=False)
        except Exception as e:
            self.message = f"Ocurrió un error: {str(e)}"
        return self._return_wizard()

    def action_enable_catv(self):
        """Habilita ONU con base a su External ID."""
        self.ensure_one()
        conn = self._get_api_client()
        self.message = ''
        try:
            json_data = conn.enable_catv(self.external_id)
            if json_data.get('status') and json_data.get('response_code') == 'success':
                self.message = json.dumps(json_data['data']['response'], indent=2, ensure_ascii=False)
            else:
                self.message = json.dumps(json_data, indent=2, ensure_ascii=False)
        except Exception as e:
            self.message = f"Ocurrió un error: {str(e)}"
        return self._return_wizard()

    def action_disable_catv(self):
        """Habilita ONU con base a su External ID."""
        self.ensure_one()
        conn = self._get_api_client()
        self.message = ''
        try:
            json_data = conn.disable_catv(self.external_id)
            if json_data.get('status') and json_data.get('response_code') == 'success':
                self.message = json.dumps(json_data['data']['response'], indent=2, ensure_ascii=False)
            else:
                self.message = json.dumps(json_data, indent=2, ensure_ascii=False)
        except Exception as e:
            self.message = f"Ocurrió un error: {str(e)}"
        return self._return_wizard()

    def action_authorize_onu(self):
        self.ensure_one()
        conn = self._get_api_client()
        self.message = ''
        try:
            json_data = conn.authorize_onu(self.payload_authorize)
            if json_data.get('status') and json_data.get('response_code') == 'success':
                self.message = json.dumps(json_data['data']['response'], indent=2, ensure_ascii=False)
            else:
                self.message = json.dumps(json_data, indent=2, ensure_ascii=False)
        except Exception as e:
            self.message = f"Ocurrió un error: {str(e)}"
        return self._return_wizard()

    def action_all_onus_gps(self):
        self.ensure_one()
        conn = self._get_api_client()
        self.message = ''
        try:
            json_data = conn.get_all_onus_gps_coordinates()
            if json_data.get('status') and json_data.get('response_code') == 'success':
                self.message = json.dumps(json_data['data']['onus'], indent=2, ensure_ascii=False)
            else:
                self.message = json.dumps(json_data, indent=2, ensure_ascii=False)
        except Exception as e:
            self.message = f"Ocurrió un error: {str(e)}"
        return self._return_wizard()