import logging

from odoo import fields, models, api

_logger = logging.getLogger(__name__)


class ProjectTask(models.Model):
    _inherit = "project.task"

    subscription_service_address = fields.Char(string='Dirección de instalación')
    subscription_device_id = fields.Many2one(
        comodel_name='fsm.equipment',
        domain="[('subscription_id','=', sale_order_id)]",
        string="Dispositivo instalado")
    task_checklist_ok = fields.Boolean(string="Checklist completado")
    onu_serial_ids = fields.Many2many(
        comodel_name='stock.lot',
        string="ONUs Instaladas",
    )

    @api.onchange('user_ids')
    def _onchange_user_ids(self):
        """Restringir ONUs a bodega asignada al usuario"""
        for task in self:
            location = task.user_ids[0].stock_location_id
            if location:
                quants = self.env['stock.quant'].search([
                    ('location_id', '=', location.id),
                    ('quantity', '>', 0)
                ])
                lot_ids = quants.mapped('lot_id').ids
                # Quitar ONUs que ya no estén en la bodega
                task.onu_serial_ids = [(3, lot.id) for lot in task.onu_serial_ids if lot.id not in lot_ids]
                return {'domain': {'onu_serial_ids': [('id', 'in', lot_ids)]}}
        return {'domain': {'onu_serial_ids': []}}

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
        pass
        # for task in self:
        #     if
        #     for onu in task.onu_serial_ids:
        #         task.subscription_device_id.action_activate_device()
        #     else:
        #         raise UserError("No hay dispositivo asignado para activar")

    def action_fsm_validate(self):
        res = super().action_fsm_validate()

        for task in self:
            if task.onu_serial_ids:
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
                    move_line = self.env['stock.move.line'].create({
                        'move_id': move.id,
                        'product_id': lot.product_id.id,
                        'lot_id': lot.id,
                        'qty_done': 1,
                        'product_uom_id': lot.product_id.uom_id.id,
                        'location_id': tech_location.id,
                        'location_dest_id': client_location.id,
                    })
                    # Actualizar contrato en el lote
                    lot.write({'x_contract_id': task.x_contract_id.id})

                picking.action_confirm()
                picking.action_assign()
                picking.button_validate()

        return res
