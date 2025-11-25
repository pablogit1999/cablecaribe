from odoo import models, fields


class ExonerationInstitution(models.Model):
    _name = "exo.institution"

    # ==============================================================================================
    #                                          EXONERATIONS
    # ==============================================================================================

    active = fields.Boolean(
        default=True
    )

    code = fields.Char()
    name = fields.Char()
