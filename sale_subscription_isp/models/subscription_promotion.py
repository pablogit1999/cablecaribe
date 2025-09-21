from odoo import models, fields, api
from odoo.exceptions import UserError, ValidationError


class SubscriptionPromotion(models.Model):
    _name = "subscription.promotion"
    _description = "Promociones"
    _order = "date_from desc"

    name = fields.Char(string="Nombre", required=True, help="Nombre identificativo de la promoción")
    date_from = fields.Date(string="Fecha de Inicio", required=True, default=fields.Date.today)
    date_end = fields.Date(string="Fecha de Fin", required=True)
    activation = fields.Boolean(string="Promoción Activa", default=True,
                                help="Indica si la promoción está actualmente activa")

    # Campos de porcentaje de descuento para cada mes
    first_discount = fields.Float(string="Primer mes (%)", default=0.0, help="Porcentaje de descuento para primer mes")
    second_discount = fields.Float(string="Segunndo mes (%)", default=0.0, help="Porcentaje de descuento para segundo mes")
    third_discount = fields.Float(string="Tercer mes (%)", default=0.0, help="Porcentaje de descuento para tercer mes")
    fourth_discount = fields.Float(string="Cuarto mes (%)", default=0.0, help="Porcentaje de descuento para cuarto mes")
    fifth_discount = fields.Float(string="Quinto mes (%)", default=0.0, help="Porcentaje de descuento para quinto mes")
    sixth_discount = fields.Float(string="Sexto mes (%)", default=0.0, help="Porcentaje de descuento para sexto mes")

    # Campos calculados
    active_days = fields.Integer(string="Días activa", compute="_compute_active_days", store=False)
    is_currently_active = fields.Boolean(string="Activa actualmente", compute="_compute_currently_active", store=False)

    month_free = fields.Boolean(string="Mes Gratis", default=False)

    @api.depends('date_from', 'date_end')
    def _compute_active_days(self):
        for record in self:
            if record.date_from and record.date_end:
                start_date = fields.Date.from_string(record.date_from)
                end_date = fields.Date.from_string(record.date_end)
                record.active_days = (end_date - start_date).days
            else:
                record.active_days = 0

    @api.depends('date_from', 'date_end', 'activation')
    def _compute_currently_active(self):
        today = fields.Date.today()
        for record in self:
            if (record.activation and
                    record.date_from and record.date_end and
                    record.date_from <= today <= record.date_end):
                record.is_currently_active = True
            else:
                record.is_currently_active = False

    @api.constrains('date_from', 'date_end')
    def _check_dates(self):
        for record in self:
            if record.date_from and record.date_end and record.date_end < record.date_from:
                raise ValidationError("La fecha de fin no puede ser anterior a la fecha de inicio")
