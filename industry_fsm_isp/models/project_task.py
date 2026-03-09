import logging

from odoo import fields, models, api, _
from odoo import tools
import json

from odoo.exceptions import UserError
from odoo.addons.smartolt_connector.models.connection import ConnectionSmartoltApi

_logger = logging.getLogger(__name__)

def _safe_json(val):
    """Helper opcional para mostrar json bonito en el chatter."""
    try:
        return json.dumps(val, ensure_ascii=False, indent=2)
    except Exception:
        return tools.ustr(val)


class ProjectTask(models.Model):
    _inherit = "project.task"

    @api.model
    def _default_user_ids(self):
        return False


    task_checklist_ok = fields.Boolean(string="Checklist completado")
    onu_serial_domain = fields.Binary(string='onu serial domain', compute='_compute_onus_domain')
    user_ids = fields.Many2many(default=_default_user_ids)
    onu_serial_id = fields.Many2one(
        comodel_name='stock.lot',
        domain='onu_serial_domain',
        string="ONU",
    )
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
            ('support_internet', 'Soporte Internet'),
            ('support_tv', 'Soporte TV'),
            ('transfer', 'Traslado'),
            ('tv_additional', 'Mano de Obra TV adicional'),
            ('change_onu', 'Cambio de ONU'),
            ('cut', 'Corte'),
            ('retire', 'Retiro'),
            ('external disconnection','Desconexión externa'),
            ('support_net', 'Soporte Redes'),
        ]
    )
    reason_id = fields.Many2one('task.reason', string='Motivo', ondelete='restrict',
                                domain="[('service_type', '=', service_type)]")

    solution_id = fields.Many2one('task.solution', string='Solución', ondelete='restrict',)

    contract_id = fields.Many2one('sale.order', string='Contrato', domain="[]")
    location_id = fields.Many2one('res.partner', related='contract_id.location_id', store='True')

    fiber_begin = fields.Integer(string='Fibra Inicial')
    fiber_end = fields.Integer(string='Fibra Final')
    total_fiber = fields.Integer(string='Fibra Total', compute='compute_total_fiber')

    client_picking_id = fields.Many2one('stock.picking', string='Transferencia de Onu')
    out_picking_id = fields.Many2one('stock.picking', string='Egreso Materiales')
    client_return_picking_id = fields.Many2one('stock.picking', string='Retiro de ONU')
    internal_return_picking_id = fields.Many2one('stock.picking', 'Devolución de Onu')
    subs_onu_serial_id = fields.Many2one('stock.lot', related='contract_id.onu_serial_id', store=True)
    install_onu_done = fields.Boolean('Instalar ONU')
    retire_onu_done = fields.Boolean('Retiro realizado')
    return_onu_done = fields.Boolean('Devolución realizada')
    intermediate_onu_serial_id = fields.Many2one('stock.lot')
    # show_not_report_warning = fields.Boolean(
    #     compute='_compute_show_not_report_warning',
    #     store=False
    # )
    has_other_tasks = fields.Boolean(
        compute='_compute_has_other_tasks'
    )

    still_with_pending_task = fields.Html(
        string='Advertencia de tarea existente',
        compute='_compute_still_with_pending_task_html',
        sanitize=False
    )
    se_sequence = fields.Char(
        string='Secuencia Única',
        readonly=True,
        copy=False,
        default='Nuevo'
    )

    @api.model
    def create(self, vals):
        project_id = vals.get('project_id')
        if project_id and vals.get('se_sequence', 'Nuevo') == 'Nuevo':
            project = self.env['project.project'].browse(project_id)
            if project.is_fsm:
                vals['se_sequence'] = self.env['ir.sequence'].next_by_code(
                    'project.task.se.sequence'
                )
        return super().create(vals)

    @api.depends('contract_id')
    def _compute_has_other_tasks(self):
        for task in self:
            if not task.contract_id:
                task.has_other_tasks = False
                continue

            domain = [('contract_id', '=', task.contract_id.id)]

            # SOLO excluir el id si el registro ya existe en BD
            if task.id:
                domain.append(('id', '!=', task.id))

            count = self.env['project.task'].search_count(domain)
            task.has_other_tasks = count > 0

    @api.depends('contract_id','has_other_tasks')
    def _compute_still_with_pending_task_html(self):
        for task in self:
            task.still_with_pending_task = (
                """
                <strong>Advertencia:</strong> Está intentando crear una tarea sin antes finalizar la existente.
                <br/>
                por favor finalice primero la tarea existente para este contrato'.
                """
                if task.has_other_tasks else ''
            )

    @api.depends('fiber_begin', 'fiber_end')
    def compute_total_fiber(self):
        for task in self:
            task.total_fiber = task.fiber_begin - task.fiber_end


    @api.depends('user_ids')
    def _compute_onus_domain(self):
        """Restringir ONUs a bodega asignada al usuario"""
        for task in self:
            if task.user_ids:
                location = self.env['stock.location'].search([('user_id', '=', self.env.user.id)], limit=1)
                # location = task.user_ids[0].stock_location_id if task.user_ids else False
                if location and not task.fsm_done:
                    quants = self.env['stock.quant'].search([
                        ('location_id', 'in', location.ids),
                        ('quantity', '>', 0)
                    ])
                    lot_ids = quants.mapped('lot_id').ids
                    # Quitar ONU's que ya no estén en la bodega
                    # task.onu_serial_ids = [(3, lot.id) for lot in task.onu_serial_ids if lot.id not in lot_ids]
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
                        # task.onu_serial_ids = [(3, lot.id) for lot in task.onu_serial_ids if lot.id not in lot_ids]
                        task.onu_serial_domain = [('id', 'in', lot_ids)]
                        continue

            # fallback obligatorio
            task.onu_serial_domain = [('id', '=', False)]

    def action_authorize_device(self):
        self.ensure_one()
        messages = []
        installment = self.contract_id.installment_ids.search([
            ('subscription_id', '=', self.contract_id.id),
            ('name', '=', '100000')
        ], limit=1)
        if not self.nap:
            raise UserError(_('Debe ingresar una Nap'))

        # if self.contract_id.subscription_state == '3_progress' and installment and installment.state == 'paid':
        if self.contract_id:
            company = self.company_id or self.env.company
            conn = ConnectionSmartoltApi(company.smartolt_url, company.smartolt_api_key)
            state = ''
            for onu in self.onu_serial_id:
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
                                vlan_dict = next((item for item in vlans if "internet" in item.get("description", "").lower()), None)
                                # _logger.info("vlan_dict: %s", vlan_dict)
                                vlan = vlan_dict['vlan']
                                # _logger.info("vlan: %s", vlan)
                                upload_speed_profile_name = self.contract_id.sale_plan_id.speed_profile_up.name
                                download_speed_profile_name = self.contract_id.sale_plan_id.speed_profile_down.name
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
                                    'name': self.contract_id.contract_number,
                                    'address_or_comment': self.nap,
                                    # 'onu_external_id': onu_id['sn'],
                                    'upload_speed_profile_name': upload_speed_profile_name,
                                    'download_speed_profile_name': download_speed_profile_name
                                }
                                # _logger.info("Payload authorize_onu: %s", payload_authorize)
                                json_data_authorize = conn.authorize_onu(payload_authorize)
                                _logger.info("Respuesta authorize_onu: %s", json_data_authorize)
                                if json_data_authorize.get('status') and json_data_authorize.get('response_code') == 'success':
                                    self.authorize_state = True
                                    self.message_post(body='Onu autorizada en SmartOLT')
                                else:
                                    self.authorize_state = False
                                    # Intentamos obtener algún mensaje de error "bonito"
                                    error_msg = (
                                            json_data_authorize.get('message')
                                            or json_data_authorize.get('error')
                                            or _safe_json(json_data_authorize)
                                    )
                                    self.message_post(
                                        body=_(
                                            "No se pudo autorizar la ONU %(onu)s en SmartOLT.<br/>"
                                            "<b>Mensaje:</b> %(msg)s<br/><br/>"
                                            "<b>Payload enviado:</b><br/><pre>%(payload)s</pre><br/>"
                                            "<b>Respuesta completa:</b><br/><pre>%(resp)s</pre>"
                                        ) % {
                                                 'onu': onu.name,
                                                 'msg': tools.ustr(error_msg),
                                                 'payload': _safe_json(payload_authorize),
                                                 'resp': _safe_json(json_data_authorize),
                                             }
                                    )
                                if self.contract_id.plan_type in ['tv', 'duo']:
                                    json_data_authorize = conn.enable_catv(onu_id['sn'])
                                    if json_data_authorize.get('status') and json_data_authorize.get(
                                            'response_code') == 'success':
                                        self.message_post(body='CATV activada en SmartOLT')
                                    else:
                                        self.message_post(body="Error activando CATV en SmartOLT")
                                else:
                                    json_data_authorize = conn.disable_catv(onu_id['sn'])
                                    if json_data_authorize.get('status') and json_data_authorize.get(
                                            'response_code') == 'success':
                                        self.message_post(body='CATV desactivada en SmartOLT')
                                    else:
                                        self.message_post(body="Error desactivando CATV en SmartOLT")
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
        for onu in self.onu_serial_id:
            result_msg, is_activate = self.contract_id.action_activate_service(onu.name)
            messages.append(result_msg)
            self.onu_activated = is_activate
            company = self.company_id
            conn = ConnectionSmartoltApi(company.smartolt_url, company.smartolt_api_key)
            json_data = conn.set_onu_wan_mode_dhcp(onu.name)
            json_data = conn.set_onu_mgmt_ip_dhcp(onu.name, 25)
            json_data = conn.enable_tr069(onu.name, 'SmartOLT')
        if messages:
            smartolt_message = "\n".join(messages)
            self.message_post(body=smartolt_message)
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'project.task',
            'view_mode': 'form',
            'views': [(self.env.ref('project.view_task_form2').id, 'form')],
            'res_id': self.id,
            'target': 'main',  # abre en el marco principal y limpia las migas
        }

    def action_activate_onu(self):
        self.ensure_one()
        company = self.company_id or self.env.company
        conn = ConnectionSmartoltApi(company.smartolt_url, company.smartolt_api_key)
        serial = False
        if self.subs_onu_serial_id:
            serial = self.subs_onu_serial_id.name
        if self.contract_id.serial_no:
            serial = self.contract_id.serial_no
        if not serial:
            self.message_post(body="No hay ONU en el contrato para ejecutar comando en SmartOLT")
        if serial:
            json_data = conn.enable_onu(serial)
            if json_data.get('status') and json_data.get('response_code') == 'success':
                self.message_post(body='Activación realizado con éxito en SmartOLT')
                self.contract_id.action_set_subscription_state_progress()
            else:
                self.message_post(body="Error en activación en SmartOLT")

    def action_inactivate_device(self):
        self.ensure_one()
        company = self.company_id or self.env.company
        conn = ConnectionSmartoltApi(company.smartolt_url, company.smartolt_api_key)
        serial = False
        if self.subs_onu_serial_id:
            serial = self.subs_onu_serial_id.name
        if self.contract_id.serial_no:
            serial = self.contract_id.serial_no
        if not serial:
            self.message_post(body="No hay ONU en el contrato para ejecutar comando en SmartOLT")
        if serial:
            json_data = conn.disable_onu(serial)
            if json_data.get('status') and json_data.get('response_code') == 'success':
                self.message_post(body='Corte realizado con éxito en SmartOLT')
                self.contract_id.subscription_state = '8_cut'
                self.contract_id.is_onu_olt_cut = True
                self.contract_id.activated = False
                self.contract_id.set_current_installment_amount_by_cutoff_date()
                self.contract_id.cut_date = fields.Date.context_today(self)
            else:
                self.message_post(body="Error en corte en SmartOLT")

    def action_delete_device(self):
        self.ensure_one()
        messages = []
        for onu in self.onu_serial_id:
            result_msg = self.contract_id.action_delete_service(onu.name)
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

    def action_change_location(self):
        self.ensure_one()
        company = self.company_id or self.env.company
        conn = ConnectionSmartoltApi(company.smartolt_url, company.smartolt_api_key)
        serial = False
        if self.subs_onu_serial_id:
            serial = self.subs_onu_serial_id.name
        if self.contract_id.serial_no:
            serial = self.contract_id.serial_no
        if not serial:
            raise UserError("No hay ONU en el contrato para ejecutar comando en SmartOLT")
        if serial:
            json_data = conn.move_onu(serial)
            if json_data.get('status') and json_data.get('response_code') == 'success':
                self.message_post(body='Traslado realizado con éxito en SmartOLT')
            else:
                self.message_post(body="Error en traslado en SmartOLT")

    def action_remove_onu(self):
        self.ensure_one()
        company = self.company_id or self.env.company
        conn = ConnectionSmartoltApi(company.smartolt_url, company.smartolt_api_key)
        serial = False
        if self.subs_onu_serial_id:
            serial = self.subs_onu_serial_id.name
        if self.contract_id.serial_no:
            serial = self.contract_id.serial_no
        if not serial:
            self.message_post(body="No hay ONU en el contrato para ejecutar comando en SmartOLT")
        if serial:
            serial = self.subs_onu_serial_id.name
            json_data = conn.delete_onu(serial)
            if json_data.get('status') and json_data.get('response_code') == 'success':
                self.message_post(body='Retiro realizado con éxito en SmartOLT')
                self.contract_id.subscription_state = '11_removed'
            else:
                self.message_post(body="Error en retiro en SmartOLT")

    def action_fsm_validate(self, stop_running_timers=False):
        self.ensure_one()
        # Ejecutar validación base
        res = super().action_fsm_validate(stop_running_timers=stop_running_timers)

        if self.service_type == 'install' and self.onu_serial_id:
            self.install_onu()
            if self.total_fiber > 150:
                product = self.env['product.product'].search([('default_code', '=', 'FIBRA')], limit=1)
                subtotal = product.list_price * (self.total_fiber - 150)
                total = subtotal + subtotal * 0.13
                vals = {'name': '400000',
                        'installment_observation': product.name,
                        'product_price': product.list_price,
                        'tax_iva': subtotal * 0.13,
                        'amount_total': subtotal + subtotal * 0.13,
                        'subscription_id': self.contract_id.id,
                        'partner_id': self.contract_id.partner_id.id,
                        'contract_number': self.contract_id.contract_number,
                        'product_id': product.id,
                        'product_qty': self.total_fiber - 150,
                        'start': fields.Date.today(),
                        'end': fields.Date.today(),
                        'due' : fields.Date.today(),
                        }
                self.contract_id.installment_ids.create(vals)
                self.contract_id.message_post(body="Se uso {}mts de FIBRA".format(self.total_fiber))
        if self.service_type == 'transfer':
            self.contract_id.location_id.street = self.new_street
            self.contract_id.location_id.street2 = self.new_street2
            self.contract_id.location_id.zip = self.new_zip
            self.contract_id.location_id.city = self.new_city
            self.contract_id.location_id.state_id = self.new_state_id
            self.contract_id.location_id.country_id = self.new_country_id
            self.contract_id.location_id.county_id = self.new_county_id
            self.contract_id.location_id.district_id = self.new_district_id
            self.contract_id.location_id.neighborhood_id = self.new_neighborhood_id
            self.contract_id.location_id.partner_latitude = self.new_partner_latitude
            self.contract_id.location_id.partner_longitude = self.new_partner_longitude

            # Todo comando de activacion de traslado
        if self.service_type == 'retire':
            if not self.user_ids:
                raise UserError("No hay técnico asignado")
            if not self.retire_onu_done:
                raise UserError("Debes retirar la ONU del cliente y devolverla a tu Bodega")
            if not self.return_onu_done:
                raise UserError("Debe devolver la ONU a Bodega")
        if self.service_type == 'change_onu':

            self.retire_onu()
            self.install_onu()
            if not self.return_onu_done:
                raise UserError("Debe devolver la ONU a Bodega")
            if not self.install_onu_done:
                raise UserError("Debe instalar la ONU")
        self.contract_id.partner_latitude = self.subs_partner_latitude
        self.contract_id.partner_longitude = self.subs_partner_longitude
        self.stage_id = self.env.ref('industry_fsm.planning_project_stage_3')
        return res

    @api.onchange('contract_id', 'service_type')
    def _onchange_contract_id(self):
        if self.contract_id:
            self.partner_id = self.contract_id.partner_id
            self.subs_street = self.contract_id.street
            self.subs_street2 = self.contract_id.street2
            self.subs_country_id = self.contract_id.country_id.id
            self.subs_state_id = self.contract_id.state_id.id
            self.subs_county_id = self.contract_id.county_id.id
            self.subs_district_id = self.contract_id.district_id.id
            self.subs_city = self.contract_id.city
            self.subs_neighborhood_id = self.contract_id.neighborhood_id.id
            self.subs_partner_latitude = self.contract_id.partner_latitude
            self.subs_partner_longitude = self.contract_id.partner_longitude
            self.nap = self.contract_id.nap
        if self.service_type and self.contract_id:
            # obtener la selección (puede ser lista o función)
            selection = self._fields['service_type'].selection
            if callable(selection):
                selection = selection(self)

            selection_dict = dict(selection)
            service_type_label = selection_dict.get(self.service_type, '')
            self.name = f"{self.contract_id.contract_number} - {service_type_label}"

    def install_onu(self):
        # Si es instalación y hay ONUS
        if not self.onu_serial_id:
            raise UserError("Debe seleccionar una ONU")
        if not self.nap:
            raise UserError("Debe ingresar un nap")
        if not self.precinto:
            raise UserError("Debe ingresar un precinto")

        if not self.user_ids:
            raise UserError("Debe asignar un técnico a la orden antes de continuar.")

        tech_location = self.env['stock.location'].search(
            [('user_id', '=', self.user_ids[0].id)],
            limit=1
        )

        if not tech_location:
            raise UserError('El técnico no tiene bodega')
        client_location = self.company_id.customer_location_id
        picking = self.env['stock.picking'].create({
            'picking_type_id': self.env.ref('stock.picking_type_internal').id,
            'location_id': tech_location.id,
            'location_dest_id': client_location.id,
            'partner_id': self.partner_id.id,
            'origin': self.name,
            'project_task_id': self.id,
        })
        for lot in self.onu_serial_id:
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
            lot.write({'subscription_id': self.contract_id.id})
            self.contract_id.serial_no = lot.name
            self.contract_id.onu_serial_id = lot.id
        picking.action_confirm()
        picking.action_assign()
        picking.button_validate()
        self.client_picking_id = picking.id
        self.contract_id.nap = self.nap
        self.contract_id.precinto = self.precinto
        self.install_onu_done = True

    def retire_onu(self):
        if not self.user_ids:
            raise UserError("No hay técnico asignado")
        tech_location = self.env['stock.location'].search([('user_id', '=', self.user_ids[0].id)], limit=1)
        if not tech_location:
            raise UserError('El técnico no tiene bodega')
        client_location = self.company_id.customer_location_id
        picking = self.env['stock.picking'].create({
            'picking_type_id': self.env.ref('stock.picking_type_internal').id,
            'location_id': client_location.id,
            'location_dest_id': tech_location.id,
            'partner_id': self.partner_id.id,
            'origin': self.name,
            'project_task_id': self.id,
        })
        if not self.subs_onu_serial_id:
            raise UserError("Contrato sin Serial/ONU")
        for lot in self.subs_onu_serial_id:
            move = self.env['stock.move'].create({
                'name': lot.product_id.display_name,
                'product_id': lot.product_id.id,
                'product_uom_qty': 1,
                'product_uom': lot.product_id.uom_id.id,
                'picking_id': picking.id,
                'location_id': client_location.id,
                'location_dest_id': tech_location.id,
            })
            self.env['stock.move.line'].create({
                'move_id': move.id,
                'product_id': lot.product_id.id,
                'lot_id': lot.id,
                'quantity': 1,
                'product_uom_id': lot.product_id.uom_id.id,
                'location_id': client_location.id,
                'location_dest_id': tech_location.id,
            })
            # Actualizar contrato en el lote
            lot.write({'subscription_id': self.contract_id.id})
            self.contract_id.serial_no = lot.name
            self.contract_id.onu_serial_id = lot.id
        picking.action_confirm()
        picking.action_assign()
        picking.button_validate()
        self.client_return_picking_id = picking.id
        self.contract_id.nap = None
        self.contract_id.precinto = None
        self.contract_id.serial_no = None
        self.intermediate_onu_serial_id = self.subs_onu_serial_id
        self.contract_id.onu_serial_id = None
        self.client_return_picking_id = picking.id
        self.retire_onu_done = True

    def return_onu(self):
        if not self.user_ids:
            raise UserError("No hay técnico asignado")
        tech_location = self.env['stock.location'].search([('user_id', '=', self.user_ids[0].id)], limit=1)
        if not tech_location:
            raise UserError('El técnico no tiene bodega')
        dest_location = self.project_id.internal_return_picking_type_id.default_location_dest_id
        picking = self.env['stock.picking'].create({
            'picking_type_id': self.project_id.internal_return_picking_type_id.id,
            'location_id': tech_location.id,
            'location_dest_id': dest_location.id,
            'partner_id': self.partner_id.id,
            'origin': self.name,
            'project_task_id': self.id,
        })
        lot = self.intermediate_onu_serial_id
        move = self.env['stock.move'].create({
            'name': lot.product_id.display_name,
            'product_id': lot.product_id.id,
            'product_uom_qty': 1,
            'product_uom': lot.product_id.uom_id.id,
            'picking_id': picking.id,
            'location_id': tech_location.id,
            'location_dest_id': dest_location.id,
        })
        self.env['stock.move.line'].create({
            'move_id': move.id,
            'product_id': lot.product_id.id,
            'lot_id': lot.id,
            'quantity': 1,
            'product_uom_id': lot.product_id.uom_id.id,
            'location_id': tech_location.id,
            'location_dest_id': dest_location.id,
        })
        # Actualizar contrato en el lote
        lot.write({'subscription_id': self.contract_id.id})
        picking.action_confirm()
        picking.action_assign()
        picking.button_validate()
        self.internal_return_picking_id = picking.id
        self.return_onu_done = True

    @api.constrains('user_ids', 'planned_date_begin')
    def set_planned_stage(self):
        for record in self:
            if record.stage_id.id == self.env.ref('industry_fsm.planning_project_stage_0').id and record.planned_date_begin and record.user_ids:
                record.stage_id = self.env.ref('industry_fsm.planning_project_stage_1')
            if record.stage_id.id == self.env.ref('industry_fsm.planning_project_stage_1').id and (not record.planned_date_begin or not record.user_ids):
                record.stage_id = self.env.ref('industry_fsm.planning_project_stage_0')

    def action_out_picking(self):
        self.ensure_one()
        Picking = self.env['stock.picking']

        # Si ya existe un picking, solo lo abrimos
        if self.out_picking_id:
            picking = self.out_picking_id
        else:
            # Buscar tipo de picking de salida
            picking_type = self.project_id.out_picking_type_id
            if not picking_type:
                raise UserError("No hay tipo de picking de salida definido para este proyecto")
            if not self.user_ids:
                raise UserError("No hay técnico asignado")
            tech_location = self.env['stock.location'].search([('user_id', '=', self.user_ids[0].id)], limit=1)
            if not tech_location:
                raise UserError('El técnico no tiene bodega')

            # Valores mínimos para crear el picking
            vals = {
                'picking_type_id': picking_type.id if picking_type else False,
                'origin': getattr(self, 'name', False),
                'partner_id': getattr(self, 'partner_id', False) and self.partner_id.id,
                'location_id': tech_location.id,
                'project_task_id': self.id,
            }

            picking = Picking.create(vals)

            # Guardar relación en el registro actual
            self.out_picking_id = picking.id

        # Abrir el picking en vista formulario
        return {
            'type': 'ir.actions.act_window',
            'name': 'Salida',
            'res_model': 'stock.picking',
            'view_mode': 'form',
            'target': 'current',  # 'new' si lo quieres en popup
            'res_id': picking.id,
        }

    @api.constrains('state')
    def check_state(self):
        for record in self:
            if record.is_fsm and not record.fsm_done and record.state == '1_done':
                raise UserError("La Orden de servicio no ha sido Finalizada")

    def unlink(self):
        for record in self:
            raise UserError("No se puede eliminar una Orden de servicio")

