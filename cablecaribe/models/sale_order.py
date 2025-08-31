from odoo import fields, models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    contract_id = fields.Char(string="ID contracto")

    state = fields.Selection(
        selection_add=[
            ('cut', 'Cortado'),
            ('to_install', 'Por Instalar'),
            ('to_reinstall', 'Por Reinstalar'),
            ('removed', 'Retirado'),
            ('rejected', 'Rechazado'),
        ],
        ondelete={
            'cut': 'cascade',
            'to_install': 'cascade',
            'to_reinstall': 'cascade',
            'removed': 'cascade',
            'rejected': 'cascade',
        }
    )

    renewal_date = fields.Date(string="Fecha renovación")

    plan_type = fields.Selection(
        string='Tipo plan',
        selection=[('simple', 'Internet'),
                   ('duo', 'Internet + CATV'),
                   ('tv', 'CATV'), ],
        required=True, )

    customer_type = fields.Selection([
        ('corporate', 'Coorporativo'),
        ('residential', 'Residencial'),
        ('standard', 'Normal'),
        ('other', 'Otro'),
    ], string="Tipo cliente", required=True)

    route_type = fields.Char(string="Tipo ruta")
