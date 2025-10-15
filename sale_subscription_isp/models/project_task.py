import logging

from odoo import fields, models, api, _

_logger = logging.getLogger(__name__)


class ProjectTask(models.Model):
    _inherit = "project.task"

    subscription_service_address = fields.Char(string='Dirección de instalación')
    it_is_an_installation = fields.Boolean(_('Es una instalación'))
