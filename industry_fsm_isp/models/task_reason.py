# -*- coding: utf-8 -*-
from odoo import models, fields

class TaskReason(models.Model):
    _name = "task.reason"
    _description = "Motivo de la orden"

    name = fields.Char(required=True)
    code = fields.Char(required=True)
    service_type = fields.Selection(
        string='Tipo Servicio',
        selection=[
            ('install', 'Instalación'),
            ('support_internet', 'Soporte Internet'),
            ('support_tv', 'Soporte TV'),
            ('transfer', 'Traslado'),
            ('tv_additional', 'Mano de Obra TV adicional'),
            ('change_onu', 'Cambio de ONU'),
            ('cut', 'Corte'),
            ('retire', 'Retiro'),
            ('external disconnection', 'Desconexión externa'),
            ('support_net', 'Soporte Redes'),
        ]
    )

    _sql_constraints = [
        ('code_uniq', 'unique (name)', """Código debe ser único"""),
    ]