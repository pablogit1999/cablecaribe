import logging

from odoo import fields, models, api, _

_logger = logging.getLogger(__name__)


class ProjectTask(models.Model):
    _inherit = "project.task"

    subscription_service_address = fields.Char(string='Dirección de instalación')
    task_checklist_ok = fields.Boolean(string="Checklist completado")
    onu_serial_domain = fields.Binary(string='onu serial domain', compute='_compute_onus_domain')
    onu_serial_ids = fields.Many2many(
        comodel_name='stock.lot',
        domain='onu_serial_domain',
        string="ONUs Instaladas",
    )
    it_is_an_installation = fields.Boolean(_('Es una instalación'))
    smartolt_message = fields.Text('Mensaje')
    onu_mode = fields.Selection(
        string='Modelo de onu',
        selection=[('Routing', 'Routing'), ('Bridging', 'Bridging')],
        default='Routing'
    )
    zone = fields.Char(string='Zona')
    odb = fields.Char(string='ODB', default='Splitter325')
    authorize_state = fields.Boolean(
        string='Autorizada',
        readonly=False,
        required=False)
    onu_activated = fields.Boolean(
        string='ONU Activa',
        readonly=False,
        required=False)


    @ api.depends('user_ids')
    def _compute_onus_domain(self):
        """Restringir ONUs a bodega asignada al usuario"""
        for task in self:
            if task.user_ids:
                location = task.user_ids[0].stock_location_id if task.user_ids else False
                if location:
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

    def action_create_device_delivery(self):
        picking = self.env['stock.picking'].create({
            'partner_id': self.partner_id.id,
            'picking_type_id': self.env.ref('stock.picking_type_out').id,
            'location_id': self.env.ref('stock.stock_location_cuadrilla').id,
            'location_dest_id': self.env.ref('stock.stock_location_customers').id,
            'origin': f'Entrega dispositivos - {fields.Date.today()}',
            'move_ids_without_package': [(0, 0, {
                'name': 'Dispositivo para instalación',
                'product_id': self.subscription_device_id.product_id.id if self.subscription_device_id else False,
                'product_uom_qty': 1,
                'product_uom': self.subscription_device_id.product_id.uom_id.id if self.subscription_device_id else False,
            })]
        })
        self.subscription_device_id.state = 'assigned'
        self.device_delivery_picking_id = picking.id
        return True

    def action_authorize_device(self):
        self.ensure_one()
        messages = []
        for onu in self.onu_serial_ids:
            result_msg = self.sale_order_id.action_authorize_service(onu.name, self.zone, self.odb, self.onu_mode)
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

    def action_activate_device(self):
        self.ensure_one()
        messages = []
        for onu in self.onu_serial_ids:
            result_msg = self.sale_order_id.action_activate_service(onu.name)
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
        if self.it_is_an_installation and self.onu_serial_ids:
            tech_location = task.user_id.stock_location_id
            client_location = task.partner_id.property_stock_customer
            picking = self.env['stock.picking'].create({
                'picking_type_id': self.env.ref('stock.picking_type_internal').id,
                'location_id': tech_location.id,
                'location_dest_id': client_location.id,
                'partner_id': task.partner_id.id,
                'origin': task.name,
            })
            for lot in task.onu_serial_ids:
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
                    'qty_done': 1,
                    'product_uom_id': lot.product_id.uom_id.id,
                    'location_id': tech_location.id,
                    'location_dest_id': client_location.id,
                })
                # Actualizar contrato en el lote
                lot.write({'subscription_id': task.sale_order_id.id})
            picking.action_confirm()
            picking.action_assign()
            picking.button_validate()

        return res
