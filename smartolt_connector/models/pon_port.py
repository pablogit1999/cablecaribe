from odoo import models, fields, _
from odoo.addons.smartolt_connector.models.connection import ConnectionSmartoltApi
from odoo.exceptions import UserError

class OltPonPort(models.Model):
    _name = 'smartolt.pon.port'
    _description = 'OLT PON Port'
    _rec_name = 'display_name'

    olt_id = fields.Many2one('smartolt.olt', string="OLT",  )
    board = fields.Char(string="Board")
    pon_port = fields.Char(string="PON Port")
    pon_type = fields.Selection(
        [('GPON', 'GPON'), ('EPON', 'EPON')],
        string="PON Type"
    )
    admin_status = fields.Selection(
        [('Enabled', 'Enabled'), ('Disabled', 'Disabled')],
        string="Admin Status"
    )
    operational_status = fields.Selection(
        [('Up', 'Up'), ('Down', 'Down')],
        string="Operational Status"
    )
    description = fields.Char(string="Description")
    min_range = fields.Char(string="Min Range")
    max_range = fields.Char(string="Max Range")
    tx_power = fields.Char(string="TX Power (dBm)")
    onus_count = fields.Integer(string="ONUs Count")
    online_onus_count = fields.Integer(string="Online ONUs")
    average_signal = fields.Float(string="Average Signal (dBm)")

    display_name = fields.Char(
        compute="_compute_display_name", store=False
    )

    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f"OLT {rec.olt_id.name or ''} - Board {rec.board} - Port {rec.pon_port}"

    def import_from_array(self, data_list, olt_id):
        for item in data_list:
            vals = {
                'olt_id': olt_id,
                'board': item.get('board'),
                'pon_port': item.get('pon_port'),
                'pon_type': item.get('pon_type'),
                'admin_status': item.get('admin_status'),
                'operational_status': item.get('operational_status'),
                'description': item.get('description'),
                'min_range': item.get('min_range'),
                'max_range': item.get('max_range'),
                'tx_power': item.get('tx_power'),
                'onus_count': item.get('onus_count', 0),
                'online_onus_count': item.get('online_onus_count', 0),
                'average_signal': item.get('average_signal', 0),
            }

            existing = self.search([
                ('olt_id', '=', olt_id),
                ('board', '=', item.get('board')),
                ('pon_port', '=', item.get('pon_port')),
            ], limit=1)

            if existing:
                existing.write(vals)
            else:
                self.create(vals)

    def action_fetch_pon_port(self):
        conn = ConnectionSmartoltApi(self.env.company.smartolt_url, self.env.company.smartolt_api_key)
        try:
            olt_ids = self.env['smartolt.olt'].search([], limit=1)
            for olt in olt_ids:
                resp = conn.get_olt_pon_port(olt.external_id)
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
