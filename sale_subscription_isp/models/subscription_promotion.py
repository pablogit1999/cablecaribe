from odoo import models, fields, api
from odoo.exceptions import UserError, ValidationError


class SubscriptionPromotion(models.Model):
    _name = "subscription.promotion"
    _description = "Promociones"
    _order = "sequence"

    sequence = fields.Integer(string="Secuencia", default=10)

    name = fields.Char(string="Nombre", required=True, help="Nombre identificativo de la promoción")
    date_from = fields.Date(string="Fecha de Inicio", required=True, default=fields.Date.today)
    date_end = fields.Date(string="Fecha de Fin", required=True)
    active = fields.Boolean(string="Promoción Activa", default=True,
                                help="Indica si la promoción está actualmente activa")
    promo_type = fields.Selection(
        string='Tipo promoción',
        selection=[('disc', 'Descuentos mensualidad'),
                   ('cort', 'Cortesía Instalación'), ],
        default='disc',
        required=False, )
    subs_discount    = fields.Float('% Porcentaje de descuento en la instalación', default=50.0,)
    salespeople = fields.Many2many(
        comodel_name='res.partner',
        string='Vendedores'
    )
    recurrent_discount = fields.Boolean()
    recurrent_discount_percentage = fields.Float(string="Porcentaje de descuento recurrentes", default=0.0)
    # Campos de porcentaje de descuento para cada mes
    first_discount = fields.Float(string="Primer mes (%)", default=0.0, help="Porcentaje de descuento para primer mes")
    second_discount = fields.Float(string="Segundo mes (%)", default=0.0,
                                   help="Porcentaje de descuento para segundo mes")
    third_discount = fields.Float(string="Tercer mes (%)", default=0.0, help="Porcentaje de descuento para tercer mes")
    fourth_discount = fields.Float(string="Cuarto mes (%)", default=0.0, help="Porcentaje de descuento para cuarto mes")
    fifth_discount = fields.Float(string="Quinto mes (%)", default=0.0, help="Porcentaje de descuento para quinto mes")
    sixth_discount = fields.Float(string="Sexto mes (%)", default=0.0, help="Porcentaje de descuento para sexto mes")

    # Campos calculados
    active_days = fields.Integer(string="Días activa", compute="_compute_active_days", store=False)
    is_currently_active = fields.Boolean(
        string="Activa actualmente",
        compute="_compute_currently_active",
        store=True,
        readonly=True
    )

    month_free = fields.Boolean(string="Mes Gratis", default=False)

    # Campos adicionales
    description = fields.Text(string="Descripción", help="Descripción detallada de la promoción")
    subscription_count = fields.Integer(string="Suscripciones", compute="_compute_subscription_count",
                                        help="Número de suscripciones que usan esta promoción")
    max_usage = fields.Integer(string="Uso Máximo",
                               help="Número máximo de veces que se puede usar esta promoción (0 = ilimitado)")
    current_usage = fields.Integer(string="Uso Actual", compute="_compute_subscription_count",
                                   help="Número actual de usos")
    default_promotion_begin_month = fields.Boolean('Promoción por defecto inicio de mes')
    default_promotion_end_month = fields.Boolean('Promoción por defecto fin de mes')

    @api.depends('date_from', 'date_end')
    def _compute_active_days(self):
        for record in self:
            if record.date_from and record.date_end:
                start_date = fields.Date.from_string(record.date_from)
                end_date = fields.Date.from_string(record.date_end)
                record.active_days = (end_date - start_date).days
            else:
                record.active_days = 0

    @api.depends('date_from', 'date_end', 'active')
    def _compute_currently_active(self):
        today = fields.Date.context_today(self)
        for record in self:
            if (record.active and
                    record.date_from and record.date_end and
                    record.date_from <= today <= record.date_end):
                record.is_currently_active = True
            else:
                record.is_currently_active = False

    def _compute_subscription_count(self):
        """Contar suscripciones que usan esta promoción"""
        for record in self:
            count = self.env['sale.order'].search_count([('promotion_id', '=', record.id)])
            record.subscription_count = count
            record.current_usage = count

    @api.constrains('date_from', 'date_end')
    def _check_dates(self):
        for record in self:
            if record.date_from and record.date_end and record.date_end < record.date_from:
                raise ValidationError("La fecha de fin no puede ser anterior a la fecha de inicio")

    @api.constrains('first_discount', 'second_discount', 'third_discount', 'fourth_discount', 'fifth_discount',
                    'sixth_discount', 'recurrent_discount_percentage')
    def _check_discount_percentages(self):
        """Validar que los porcentajes de descuento estén en un rango válido"""
        for record in self:
            discounts = [
                record.first_discount, record.second_discount, record.third_discount,
                record.fourth_discount, record.fifth_discount, record.sixth_discount,
                record.recurrent_discount_percentage
            ]
            for discount in discounts:
                if discount < 0 or discount > 100:
                    raise ValidationError("Los porcentajes de descuento deben estar entre 0% y 100%")

    @api.constrains('month_free', 'first_discount', 'second_discount', 'third_discount', 'fourth_discount',
                    'fifth_discount', 'sixth_discount')
    def _check_promotion_logic(self):
        """Validar lógica de promoción"""
        for record in self:
            if record.month_free:
                discounts = [
                    record.first_discount, record.second_discount, record.third_discount,
                    record.fourth_discount, record.fifth_discount, record.sixth_discount
                ]
                if any(discount > 0 for discount in discounts):
                    raise ValidationError(
                        "No puede tener 'Mes Gratis' y descuentos por mes al mismo tiempo. Elija una opción.")

    @api.constrains('max_usage', 'current_usage')
    def _check_max_usage(self):
        """Validar uso máximo"""
        for record in self:
            if 0 < record.max_usage < record.current_usage:
                raise ValidationError(f"Esta promoción ha alcanzado su límite máximo de uso ({record.max_usage})")

    def action_view_subscriptions(self):
        """Abrir vista de suscripciones que usan esta promoción"""
        return {
            'type': 'ir.actions.act_window',
            'name': f'Suscripciones con promoción: {self.name}',
            'res_model': 'sale.order',
            'view_mode': 'tree,form',
            'domain': [('promotion_id', '=', self.id)],
            'context': {'default_promotion_id': self.id},
        }

    def action_deactivate(self):
        """Desactivar promoción"""
        for record in self:
            record.active = False

    def action_activate(self):
        """Activar promoción"""
        for record in self:
            if 0 < record.max_usage <= record.current_usage:
                raise UserError(
                    f"No se puede activar la promoción '{record.name}' porque ha alcanzado su límite máximo de uso.")
            record.active = True

    def get_applicable_discount(self, month_number):
        """Obtener el descuento aplicable para un mes específico"""
        self.ensure_one()

        if self.month_free:
            # Mes gratis no aplica descuentos directos
            return 0.0

        discount_mapping = {
            1: self.first_discount,
            2: self.second_discount,
            3: self.third_discount,
            4: self.fourth_discount,
            5: self.fifth_discount,
            6: self.sixth_discount,
        }

        return discount_mapping.get(month_number, 0.0)

    def get_promotion_summary(self):
        """Obtener resumen de la promoción"""
        self.ensure_one()

        if self.month_free:
            return "Mes gratis - Primera facturación diferida"

        discounts = []
        discount_mapping = {
            1: (self.first_discount, "Primer mes"),
            2: (self.second_discount, "Segundo mes"),
            3: (self.third_discount, "Tercer mes"),
            4: (self.fourth_discount, "Cuarto mes"),
            5: (self.fifth_discount, "Quinto mes"),
            6: (self.sixth_discount, "Sexto mes"),
        }

        for month, (discount, label) in discount_mapping.items():
            if discount > 0:
                discounts.append(f"{label}: {discount}%")

        return " | ".join(discounts) if discounts else "Sin descuentos configurados"

    def get_all_active_discounts(self):
        """NUEVO MÉTODO: Obtener todos los descuentos activos de la promoción para aplicar automáticamente"""
        self.ensure_one()

        if self.month_free:
            return {'month_free': True, 'discounts': {}}

        active_discounts = {}
        discount_mapping = {
            1: self.first_discount,
            2: self.second_discount,
            3: self.third_discount,
            4: self.fourth_discount,
            5: self.fifth_discount,
            6: self.sixth_discount,
        }

        for month, discount in discount_mapping.items():
            if discount > 0:
                active_discounts[month] = discount

        return {'month_free': False, 'discounts': active_discounts}

    def get_detailed_promotion_info(self):
        """NUEVO MÉTODO: Obtener información detallada para mostrar en la vista"""
        self.ensure_one()

        info = {
            'name': self.name,
            'description': self.description or '',
            'month_free': self.month_free,
            'date_from': self.date_from,
            'date_end': self.date_end,
            'max_usage': self.max_usage,
            'current_usage': self.current_usage,
            'remaining_usage': self.max_usage - self.current_usage if self.max_usage > 0 else None,
            'discounts': []
        }

        if not self.month_free:
            discount_data = [
                (1, self.first_discount, 'Primer mes'),
                (2, self.second_discount, 'Segundo mes'),
                (3, self.third_discount, 'Tercer mes'),
                (4, self.fourth_discount, 'Cuarto mes'),
                (5, self.fifth_discount, 'Quinto mes'),
                (6, self.sixth_discount, 'Sexto mes')
            ]

            for month_num, discount, label in discount_data:
                if discount > 0:
                    info['discounts'].append({
                        'month': month_num,
                        'discount': discount,
                        'label': label
                    })

        return info

    def name_get(self):
        """Personalizar nombre mostrado"""
        result = []
        for record in self:
            status = "🟢" if record.is_currently_active else "🔴"
            free_month = " (Mes Gratis)" if record.month_free else ""

            # Agregar resumen de descuentos si no es mes gratis
            discount_summary = ""
            if not record.month_free:
                active_discounts = sum(1 for d in [
                    record.first_discount, record.second_discount, record.third_discount,
                    record.fourth_discount, record.fifth_discount, record.sixth_discount
                ] if d > 0)

                if active_discounts > 0:
                    discount_summary = f" ({active_discounts} meses con descuento)"

            display_name = f"{status} {record.name}{free_month}{discount_summary}"
            result.append((record.id, display_name))
        return result

    @api.model
    def get_active_promotions(self):
        """Obtener promociones activas y vigentes"""
        return self.search([
            ('active', '=', True),
            ('is_currently_active', '=', True)
        ])

    @api.model
    def check_promotion_availability(self, promotion_id):
        """Verificar disponibilidad de una promoción"""
        promotion = self.browse(promotion_id)
        if not promotion.exists():
            return False, "Promoción no encontrada"

        if not promotion.active:
            return False, "Promoción desactivada"

        if not promotion.is_currently_active:
            return False, "Promoción fuera de vigencia"

        if 0 < promotion.max_usage <= promotion.current_usage:
            return False, f"Promoción ha alcanzado su límite máximo ({promotion.max_usage})"

        return True, "Promoción disponible"
