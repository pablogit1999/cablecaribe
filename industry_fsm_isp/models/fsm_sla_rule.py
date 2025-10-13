# -*- coding: utf-8 -*-
from odoo import models, fields

class FSMSLARule(models.Model):
    _name = "fsm.sla.rule"
    _description = "Regla SLA por zona y tipo de orden"

    name = fields.Char(required=True)
    order_type_id = fields.Many2one("project.task.type", string="Tipo de Orden")
    zone_id = fields.Many2one("smartolt.zone", string="Zona")
    sla_hours = fields.Integer("SLA (horas)", default=24)
