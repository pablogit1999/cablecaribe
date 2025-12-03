from odoo import fields, models, api
from dateutil.relativedelta import relativedelta
import logging
_logger = logging.getLogger(__name__)

class ResPartner(models.Model):
    _inherit = "res.partner"

    birthdate_date = fields.Date("Fecha de nacimiento")
    age = fields.Integer('Edad', readonly=True, compute="_compute_age")

    zone_id = fields.Many2one(
        comodel_name="res.partner.zone",
        string="Zona",
        help="Zona del contacto."
    )

    neighborhood = fields.Char(string="Barrio")

    @api.depends("birthdate_date")
    def _compute_age(self):
        for record in self:
            age = 0
            if record.birthdate_date:
                age = relativedelta(fields.Date.today(), record.birthdate_date).years
            record.age = age

    def job_action_get_economic_activities(self):
        contacts = self.env['res.partner'].search([])

        for contact in contacts:
            try:
                existing_job = self.env['queue.job'].search([
                    ('func_string', '=', 'res.partner().action_get_economic_activities()'),
                    ('args', '=', str([contact.id])),
                    ('state', '=', 'pending')
                ], limit=1)

                if not existing_job:
                    contact.with_delay(priority=10).action_get_economic_activities()
                    _logger.info(f"Trabajo en cola para el contacto {contact.name}")
                else:
                    _logger.info(f"El trabajo ya está en cola para el contacto {contact.name}")
            except Exception as e:
                _logger.error(f"Error al ejecutar para el contacto {contact.name}: {str(e)}")
                raise ValueError(f"Error al ejecutar para el contacto {contact.name}: {str(e)}")
        return True