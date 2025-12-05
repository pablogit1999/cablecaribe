# -*- coding: utf-8 -*-
from odoo import models, fields

class TaskSolution(models.Model):
    _name = "task.solution"
    _description = "Solución de la orden"

    name = fields.Char(required=True)
    code = fields.Char(required=True)

    _sql_constraints = [
        ('code_uniq', 'unique (name)', """Código debe ser único"""),
    ]
