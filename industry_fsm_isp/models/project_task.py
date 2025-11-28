import logging

from odoo import fields, models, api
from odoo.exceptions import UserError
from odoo.addons.smartolt_connector.models.connection import ConnectionSmartoltApi

_logger = logging.getLogger(__name__)


class ProjectTask(models.Model):
    _inherit = "project.task"

    task_checklist_ok = fields.Boolean(string="Checklist completado")
    onu_serial_domain = fields.Binary(string='onu serial domain', compute='_compute_onus_domain')
    onu_serial_ids = fields.Many2many(
        comodel_name='stock.lot',
        domain='onu_serial_domain',
        string="ONU",
    )
    onu_serial_no = fields.Char(string='ONU Serial No')
    smartolt_message = fields.Text('Mensaje')
    onu_mode = fields.Selection(
        string='Modelo de onu',
        selection=[('Routing', 'Routing'), ('Bridging', 'Bridging')],
        default='Routing'
    )
    zone = fields.Char(string='Zona')
    odb = fields.Char(string='ODB', default='Splitter325')
    nap = fields.Char(string='NAP')
    precinto = fields.Char(string='Precinto')
    authorize_state = fields.Boolean(
        string='Autorizada',
        readonly=False,
        required=False)
    onu_activated = fields.Boolean(
        string='ONU Activa',
        readonly=False,
        required=False)
    service_type = fields.Selection(
        string='Tipo Servicio',
        selection=[
            ('install','Instalación'),
            ('support', 'Soporte'),
            ('internet', 'Internet'),
            ('tv', 'TV'),
            ('transfer', 'Traslado'),
            ('tb_additional', 'Mano de Obra TV adicional'),
            ('cut', 'Corte'),
            ('retire', 'Retiro')
        ]
    )
    reason = fields.Selection(
        string='Motivo',
        selection=[
            ('slow_internet', 'Internet Lento'),
            ('no_signal', 'Sin Señal'),
            ('change_password', 'Cambio de Contraseña'),
            ('bad_internet', 'Internet Lento'),
            ('bad_wifi', 'Problemas de Wifi'),
            ('change_onu', 'Cambio de ONU'),
        ]
    )
    contract_id = fields.Many2one('sale.order', string='Contrato', domain="[]")

    @api.onchange('contract_id')
    def _onchange_contract_id(self):
        self.partner_id = self.contract_id.partner_id

    @api.depends('user_ids')
    def _compute_onus_domain(self):
        """Restringir ONUs a bodega asignada al usuario"""
        for task in self:
            if task.user_ids:
                location = task.user_ids[0].stock_location_id if task.user_ids else False
                if location and not task.fsm_done:
                    quants = self.env['stock.quant'].search([
                        ('location_id', 'in', location.ids),
                        ('quantity', '>', 0)
                    ])
                    lot_ids = quants.mapped('lot_id').ids
                    # Quitar ONU's que ya no estén en la bodega
                    task.onu_serial_ids = [(3, lot.id) for lot in task.onu_serial_ids if lot.id not in lot_ids]
                    task.onu_serial_domain = [('id', 'in', lot_ids)]
                    continue
                else:
                    if task.fsm_done:
                        location = task.company_id.customer_location_id
                        quants = self.env['stock.quant'].search([
                            ('location_id', '=', location.id),
                            ('quantity', '>', 0)
                        ])
                        lot_ids = quants.mapped('lot_id').ids
                        # Quitar ONU's que ya no estén en la bodega
                        task.onu_serial_ids = [(3, lot.id) for lot in task.onu_serial_ids if lot.id not in lot_ids]
                        task.onu_serial_domain = [('id', 'in', lot_ids)]
                        continue

            # fallback obligatorio
            task.onu_serial_domain = [('id', '=', False)]

    def action_authorize_device(self):
        self.ensure_one()
        messages = []
        installment = self.sale_order_id.installment_ids.search([
            ('subscription_id', '=', self.sale_order_id.id),
            ('name', '=', '100000')
        ], limit=1)

        if self.sale_order_id.subscription_state == '3_progress' and installment and installment.state == 'paid':
            company = self.company_id or self.env.company
            conn = ConnectionSmartoltApi(company.smartolt_url, company.smartolt_api_key)
            state = ''
            for onu in self.onu_serial_ids:
                try:
                    json_data = conn.unconfigured_onus()
                    # _logger.info("Respuesta unconfigured_onus: %s", json_data)
                    if json_data.get('status') and json_data.get('response_code') == 'success':
                        onus = json_data['data']['response']
                        onu_id = next((item for item in onus if item["sn"] == onu.name), None)
                        if onu_id:
                            olt_id = onu_id['olt_id']
                            json_data_vlan = conn.get_vlans(olt_id)
                            # _logger.info("Respuesta get_vlans: %s", json_data_vlan)
                            if json_data_vlan.get('status') and json_data_vlan.get('response_code') == 'success':
                                vlans = json_data_vlan['data']['response']
                                # _logger.info("vlans: %s", vlans)
                                vlan_dict = next((item for item in vlans if item["scope"] == 'internet'), None)
                                # _logger.info("vlan_dict: %s", vlan_dict)
                                vlan = vlan_dict['vlan']
                                # _logger.info("vlan: %s", vlan)
                                upload_speed_profile_name = self.sale_order_id.sale_plan_id.speed_profile_up
                                download_speed_profile_name = self.sale_order_id.sale_plan_id.speed_profile_down
                                payload_authorize = {
                                    'olt_id': olt_id,
                                    'pon_type': onu_id['pon_type'],
                                    'board': str(onu_id['board']),
                                    'port': str(onu_id['port']),
                                    'sn': onu_id['sn'],
                                    'onu_type': onu_id['onu_type_name'],
                                    'onu_mode': self.onu_mode,
                                    'vlan': vlan,
                                    'zone': 'SAN',
                                    # 'odb': odb,
                                    'name': self.sale_order_id.contract_number,
                                    'address_or_comment': self.partner_id.street,
                                    # 'onu_external_id': onu_id['sn'],
                                    'upload_speed_profile_name': upload_speed_profile_name,
                                    'download_speed_profile_name': download_speed_profile_name
                                }
                                # _logger.info("Payload authorize_onu: %s", payload_authorize)
                                json_data_authorize = conn.authorize_onu(payload_authorize)
                                _logger.info("Respuesta authorize_onu: %s", json_data_authorize)
                                if json_data_authorize.get('status') and json_data.get('response_code') == 'success':
                                    self.authorize_state = True
                                else:
                                    self.authorize_state = False
                except Exception as e:
                    raise ValueError(f"Error al invocar API SmartOLT: {str(e)}")

            # # Retornar notificación en Odoo
            # notification = {
            #     'type': 'ir.actions.client',
            #     'tag': 'display_notification',
            #     'params': {
            #         'title': "SmartOLT",
            #         'message': f"ONU autorizada correctamente: {state}",
            #         'sticky': False,
            #     }
            # }
            return True
        else:
            notification = {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': "SmartOLT",
                    'message': f"No se pudo autorizar",
                    'sticky': False,
                }
            }
        return notification

    def action_activate_device(self):
        self.ensure_one()
        messages = []
        for onu in self.onu_serial_ids:
            result_msg, is_activate = self.sale_order_id.action_activate_service(onu.name)
            messages.append(result_msg)
            self.onu_activated = is_activate
        if messages:
            self.smartolt_message = "\n".join(messages)
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'project.task',
            'view_mode': 'form',
            'views': [(self.env.ref('project.view_task_form2').id, 'form')],
            'res_id': self.id,
            'target': 'main',  # abre en el marco principal y limpia las migas
        }

    def action_inactivate_device(self):
        self.ensure_one()
        messages = []
        for onu in self.onu_serial_ids:
            result_msg = self.sale_order_id.action_inactivate_service(onu.name)
            messages.append(result_msg)
        if messages:
            self.smartolt_message = "\n".join(messages)
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'project.task',
            'view_mode': 'form',
            'views': [(self.env.ref('project.view_task_form2').id, 'form')],
            'res_id': self.id,
            'target': 'main',  # abre en el marco principal y limpia las migas
        }

    def action_delete_device(self):
        self.ensure_one()
        messages = []
        for onu in self.onu_serial_ids:
            result_msg = self.sale_order_id.action_delete_service(onu.name)
            messages.append(result_msg)
        if messages:
            self.smartolt_message = "\n".join(messages)
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'project.task',
            'view_mode': 'form',
            'views': [(self.env.ref('project.view_task_form2').id, 'form')],
            'res_id': self.id,
            'target': 'main',  # abre en el marco principal y limpia las migas
        }

    def action_fsm_validate(self, stop_running_timers=False):
        self.ensure_one()
        # Ejecutar validación base
        res = super().action_fsm_validate(stop_running_timers=stop_running_timers)
        # Si es instalación y hay ONUS
        if self.it_is_an_installation and not self.onu_serial_ids:
            raise UserError("Debe seleccionar una ONU")
        if self.it_is_an_installation and not self.nap:
            raise UserError("Debe ingresar un nap")
        if self.it_is_an_installation and not self.precinto:
            raise UserError("Debe ingresar un precinto")
        if self.it_is_an_installation and self.onu_serial_ids:
            tech_location = self.user_ids[0].stock_location_id
            client_location = self.company_id.customer_location_id
            picking = self.env['stock.picking'].create({
                'picking_type_id': self.env.ref('stock.picking_type_internal').id,
                'location_id': tech_location.id,
                'location_dest_id': client_location.id,
                'partner_id': self.partner_id.id,
                'origin': self.name,
            })
            for lot in self.onu_serial_ids:
                move = self.env['stock.move'].create({
                    'name': lot.product_id.display_name,
                    'product_id': lot.product_id.id,
                    'product_uom_qty': 1,
                    'product_uom': lot.product_id.uom_id.id,
                    'picking_id': picking.id,
                    'location_id': tech_location.id,
                    'location_dest_id': client_location.id,
                })
                self.env['stock.move.line'].create({
                    'move_id': move.id,
                    'product_id': lot.product_id.id,
                    'lot_id': lot.id,
                    'quantity': 1,
                    'product_uom_id': lot.product_id.uom_id.id,
                    'location_id': tech_location.id,
                    'location_dest_id': client_location.id,
                })
                # Actualizar contrato en el lote
                lot.write({'subscription_id': self.sale_order_id.id})
                self.sale_order_id.serial_no = lot.name
            picking.action_confirm()
            picking.action_assign()
            picking.button_validate()
            # self.sale_order_id.serial_no = self.onu_serial_no
            self.sale_order_id.nap = self.nap
            self.sale_order_id.precinto = self.precinto
        self.sale_order_id.partner_latitude = self.subs_partner_latitude
        self.sale_order_id.partner_longitude = self.subs_partner_longitude
        return res

    @api.onchange('sale_order_id')
    def _onchange_sale_order_id(self):
        if self.sale_order_id:
            self.subs_street = self.sale_order_id.street
            self.subs_street2 = self.sale_order_id.street2
            self.subs_country_id = self.sale_order_id.country_id.id
            self.subs_state_id = self.sale_order_id.state_id.id
            self.subs_county_id = self.sale_order_id.county_id.id
            self.subs_district_id = self.sale_order_id.district_id.id
            self.subs_city = self.sale_order_id.city
            self.subs_neighborhood_id = self.sale_order_id.neighborhood_id.id
            self.subs_partner_latitude = self.sale_order_id.partner_latitude
            self.subs_partner_longitude = self.sale_order_id.partner_longitude
            self.onu_serial_no = self.sale_order_id.serial_no
            self.nap = self.sale_order_id.nap

    @api.onchange('onu_serial_ids')
    def _onchange_onu_serial_ids(self):
        if self.onu_serial_ids:
            self.onu_serial_no = self.onu_serial_ids[0].name

