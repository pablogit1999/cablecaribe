from odoo import fields, models, api


class ProjectProject(models.Model):
    _inherit = 'project.project'

    is_fsm_isp = fields.Boolean("Instalación ONUs", default=False, help="Es un proyecto de instalaciones de un ISP")

