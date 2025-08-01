from odoo import models, fields
from datetime import timedelta

class Subscription(models.Model):
    _inherit = 'sale.order'

    subscription_device_ids = fields.One2many('fsm.equipment', 'subscription_id', string="Dispositivos")
    fsm_task_id = fields.Many2one('project.task', string="Tarea de instalación")

    # def action_confirm(self):
    #     res = super().action_confirm()
    #     for sub in self:
    #         sub._create_installation_task()
    #     return res

    def _create_installation_task(self):
        """Crear una orden FSM (tarea) al confirmar la suscripción"""
        project_id = self.env['project.project'].search([('is_fsm_isp', '=', True)], limit=1)
        if not project_id:
            raise UserError("Debe existir un proyecto FSM marcado como proyecto ISP (is_fsm_isp=True)")

        task_vals = {
            'name': f'Instalación de {self.partner_id.name}',
            'partner_id': self.partner_id.id,
            'project_id': project_id.id,
            'sale_order_id': self.id,
            'planned_date_begin':fields.Date.today(),
            'date_deadline': fields.Date.today() + timedelta(days=2),
            'subscription_service_address': self.partner_id.contact_address,
        }
        self.env['project.task'].create(task_vals)