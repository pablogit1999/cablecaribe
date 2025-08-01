import logging

from odoo import fields, models

_logger = logging.getLogger(__name__)


class ProjectTask(models.Model):
    _inherit = "project.task"

    subscription_service_address = fields.Char(string='Dirección de instalación')
    subscription_device_id = fields.Many2one(
        comodel_name='fsm.equipment',
        domain="[('subscription_id','=', sale_order_id)]",
        string="Dispositivo instalado")
    task_checklist_ok = fields.Boolean(string="Checklist completado")
    equipment_delivery_picking_id = fields.Many2one('stock.picking', string="Entrega del dispositivo")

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

    def action_activate_device(self):
        for task in self:
            if task.subscription_device_id:
                task.subscription_device_id.action_activate_device()
            else:
                raise UserError("No hay dispositivo asignado para activar")
