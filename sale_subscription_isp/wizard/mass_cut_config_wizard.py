# Copyright 2025 Manexware S.A.
# License AGPL-3.0 or later

from datetime import datetime

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class MassCutConfigWizard(models.TransientModel):
    _name = 'mass.cut.config.wizard'
    _description = 'Configurar corte masivo'

    execution_date = fields.Date(
        string='Fecha de ejecución',
        required=True,
    )
    cutting_days = fields.Integer(
        string='Dias para corte',
        required=True,
    )

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        cron = self._get_mass_cut_cron()
        if 'execution_date' in fields_list:
            res['execution_date'] = cron.nextcall.date() if cron.nextcall else fields.Date.context_today(self)
        if 'cutting_days' in fields_list:
            default_days = self.env['ir.default'].sudo()._get('sale.order', 'cutting_days')
            if default_days is None:
                field_default = self.env['sale.order']._fields['cutting_days'].default
                default_days = field_default(self.env['sale.order']) if callable(field_default) else field_default
            res['cutting_days'] = default_days
        return res

    @api.constrains('cutting_days')
    def _check_cutting_days(self):
        for wizard in self:
            if wizard.cutting_days < 1:
                raise ValidationError(_('Los dias para corte deben ser mayores a cero.'))

    def _get_mass_cut_cron(self):
        cron = self.env.ref('sale_subscription_isp.ir_cron_mass_cut_service', raise_if_not_found=False)
        if not cron:
            raise UserError(_('No se encontró el cron Mass Cut Service.'))
        return cron.sudo()

    def action_apply(self):
        self.ensure_one()
        cron = self._get_mass_cut_cron()
        current_nextcall = fields.Datetime.to_datetime(cron.nextcall) or fields.Datetime.now()
        nextcall = datetime.combine(self.execution_date, current_nextcall.time())
        cron.write({'nextcall': fields.Datetime.to_string(nextcall)})

        self.env['ir.default'].sudo().set('sale.order', 'cutting_days', self.cutting_days)
        subscriptions = self.env['sale.order'].sudo().search([('is_subscription', '=', True)])
        subscriptions.write({'cutting_days': self.cutting_days})

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Configuración actualizada'),
                'message': _('Se actualizo la fecha del cron y los dias para corte.'),
                'type': 'success',
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            },
        }
