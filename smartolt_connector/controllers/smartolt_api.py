from odoo import http
from odoo.http import request
from odoo.addons.smartolt_connector.models.connection import ConnectionSmartoltApi

class SmartOLTController(http.Controller):

    @http.route('/smartolt/dashboard/data', type='json', auth='user')
    def get_olt_data(self):
        company = request.env.company
        if not company.smartolt_url or not company.smartolt_api_key:
            return {"error": "La compañía no tiene configurado SmartOLT (URL o API key)."}

        try:
            conn = ConnectionSmartoltApi(company.smartolt_url, company.smartolt_api_key)
            resp = conn.get_olts_uptime()
            if resp['status_code'] != 200:
                raise UserError(_("Error al invocar API: %s - %s") % (resp['status_code'], resp['error']))
            data = resp['data']['response']
            if not isinstance(data, list):
                raise UserError(_("La respuesta de SmartOLT no contiene una lista válida."))
        except Exception as e:
            raise UserError(_("Error al conectar con SmartOLT: %s") % str(e))

        return data or []
