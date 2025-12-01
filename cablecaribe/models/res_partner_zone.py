# -*- coding: utf-8 -*-

from odoo import fields, models

class ResPartnerZone(models.Model):
    _name = "res.partner.zone"
    _description = "Zona"

    name = fields.Char(string="Zona", required=True)
