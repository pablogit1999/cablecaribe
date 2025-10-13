# -*- coding: utf-8 -*-
from odoo import models, fields

class FSMChecklistTemplate(models.Model):
    _name = "fsm.checklist.template"
    _description = "Plantilla de Checklist FSM"

    name = fields.Char(required=True)
    order_type_id = fields.Many2one("project.task.type", string="Tipo de Orden")

class FSMChecklistItem(models.Model):
    _name = "fsm.checklist.item"
    _description = "Item de Checklist FSM"

    name = fields.Char(required=True)
    order_id = fields.Many2one("project.task", string="Orden FSM", ondelete="cascade")
    is_done = fields.Boolean("Hecho", default=False)
