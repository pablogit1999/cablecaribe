# Copyright 2025 Manexware S.A.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
import logging

from dateutil.relativedelta import relativedelta

from odoo import models, fields, api
from odoo.exceptions import ValidationError, UserError

_logger = logging.getLogger(__name__)


class SubscriptionQuickCreate(models.TransientModel):
    _name = "subscription.quick.create"
    _description = "Creación rápida de suscripción con cliente"
    _rec_name = 'vat'

    def default_get_promotion(self):
        days = self.env.company.days_begin_month_promotion or 0
        if fields.Date.context_today(self) < fields.Date.context_today(self).replace(day=days):
            return self.env['subscription.promotion'].search([('is_currently_active', '=', True),
                                                              ('active','=', True),
                                                              ('default_promotion_begin_month', '=', True)], limit=1)
        else:
            return self.env['subscription.promotion'].search([('is_currently_active', '=', True),
                                                              ('active','=', True),('default_promotion_end_month', '=', True)], limit=1)

    # Datos del cliente
    partner_name = fields.Char(string="Nombre del Cliente", required=False)
    partner_id = fields.Many2one(comodel_name='res.partner', string="Cliente")
    vat = fields.Char(string='Identificación', index=True,
                      help="El número de identificación. Los valores aquí se validarán según el formato del país. Puedes usar ‘/’ para indicar que el socio no está sujeto a impuestos.")
    street = fields.Char(string='Calle')
    street2 = fields.Char(string='Calle 2')
    zip = fields.Char(string='Código postal', change_default=True)
    city = fields.Char(string='Ciudad')
    state_id = fields.Many2one("res.country.state", string='Provincia', ondelete='restrict',
                               domain="[('country_id', '=?', country_id)]")
    country_id = fields.Many2one(
        comodel_name='res.country',
        string='País',
        default=lambda self: self.env.company.country_id.id,
        ondelete='restrict')
    country_code = fields.Char(related='country_id.code', string="Código País")
    county_id = fields.Many2one("res.country.county", string="Canton")
    district_id = fields.Many2one("res.country.district", string="Distrito")
    neighborhood_id = fields.Many2one("res.country.neighborhood", string="Barrio")
    zone_id = fields.Many2one(
        comodel_name="res.partner.zone", string="Zona", help="Zona del contacto.",
    )
    partner_latitude = fields.Float(string='Latitud', digits=(10, 7))
    partner_longitude = fields.Float(string='Longitud', digits=(10, 7))
    email = fields.Char(string='Email')
    phone = fields.Char(string='Teléfono', unaccent=False)
    mobile = fields.Char(string='Celular', unaccent=False)
    identification_id = fields.Many2one('identification.type', string='Tipo Identificación')
    quintil_user_id = fields.Many2one('cable.caribe.quintil', string='Quintil')

    # exoneracion
    has_exoneration = fields.Boolean(string='¿Tiene exoneración?', default=False)
    type_exoneration = fields.Many2one(
        comodel_name="aut.ex",
        string="Tipo de Autorización"
    )
    exoneration_number = fields.Char("Número de exoneración")
    percentage_exoneration = fields.Float(
        string="Porcentaje de exoneración del IVA",
        required=False
    )
    exoneration_article = fields.Char(
        string="Articulo de exoneración"
    )
    exoneration_incise = fields.Char(
        string="Inciso de exoneración"
    )
    oficial_institution_id = fields.Many2one(
        comodel_name="exo.institution",
        string="Emisor oficial de exoneración"
    )
    date_issue = fields.Date(
        string="Fecha de emisión"
    )
    date_expiration = fields.Date(
        string="Fecha de expiración"
    )
    date_notification = fields.Date(
        string="Last notification date"
    )


    plan_id = fields.Many2one(
        comodel_name='sale.subscription.plan', string="Plan recurrente",
        default=lambda self: self.env['sale.subscription.plan'].search([('name', '=', 'Mensual')], limit=1).id or False)
    smartolt_plan_id = fields.Many2one(
        comodel_name='smartolt.plan',
        string="Plan",
        required=False,
    )
    plan_id_name = fields.Char(string='Nombre del Plan', related='smartolt_plan_id.name', store=False)
    plan_only_tv = fields.Boolean(related='smartolt_plan_id.only_tv')
    plan_type = fields.Selection(
        string='Tipo plan',
        selection=[('simple', 'Internet'),
                   ('duo', 'Internet + CATV'),
                   ],
        default='simple',
        required=False, )
    payment_term_id = fields.Many2one(
        comodel_name='account.payment.term', string="Términos de pago",
        default=lambda self: self.env['account.payment.term'].search([('name', '=', 'Pago inmediato')],
                                                                     limit=1).id or False)
    start_date = fields.Date(string="Fecha de venta", default=fields.Date.today)
    next_invoice_date = fields.Date(string="Fecha de la siguiente factura", default=fields.Date.today)
    quintil_flag = fields.Boolean(
        string='Aplica quintil?',
        required=False)

    # NUEVA VARIABLE
    customer_type = fields.Selection([
        ('corporate', 'Corporativo'),
        ('residential', 'Residencial'),
        ('standard', 'Normal'),
        ('other', 'Otro'),
    ], string='Tipo cliente', default='standard')

    # CAMPOS DE PROMOCIÓN SIMPLIFICADOS
    promotion_activate = fields.Boolean(string='Promociones Disponibles', default=False)
    promotion_id = fields.Many2one(
        'subscription.promotion',
        string='Promoción',
        domain=[('active', '=', True), ('is_currently_active', '=', True)],
        default=default_get_promotion,
    )
    month_free_promotion = fields.Boolean(
        related='promotion_id.month_free',
        string='Mes gratis'
    )

    # Campo informativo de promoción
    promotion_preview_text = fields.Text(
        string="Promoción aplicada",
        compute="_compute_promotion_preview",
        help="Muestra los descuentos que se aplicarán con la promoción seleccionada"
    )

    # Control simple
    partner_found = fields.Boolean(string="Cliente encontrado", default=True)
    partner_not_found_message = fields.Html(string="Mensaje", readonly=True)
    # Tipo de contrato
    type_contract = fields.Selection(
        string='Tipo de contrato',
        selection=[('post', 'Postpago'),
                   ('pre', 'Prepago'), ],
        default='pre'
    )

    # NUEVOS CAMPOS PARA CONTROL DE QUINTIL
    partner_has_quintil = fields.Boolean(
        string="Cliente ya tiene quintil",
        default=False,
        help="Indica si el cliente ya tiene un quintil asignado y ha usado el beneficio"
    )
    quintil_usage_message = fields.Html(
        string="Mensaje de quintil",
        readonly=True,
        help="Mensaje informativo sobre el estado del quintil del cliente"
    )
    can_use_quintil = fields.Boolean(
        string="Puede usar quintil",
        compute="_compute_can_use_quintil",
        help="Indica si se puede usar el campo quintil para este cliente"
    )

    has_contract = fields.Boolean(
        string='Tiene contrato',
        required=False)

    user_id = fields.Many2one(
        comodel_name='res.users',
        string="Vendedor",
        domain=lambda self: "[('groups_id', '=', {}), ('share', '=', False)]".format(
            self.env.ref("sales_team.group_sale_salesman").id
        ))

    @api.model
    def default_get(self, all_fields):
        res = super().default_get(all_fields)
        company = self.env.company
        if 'country_id' in all_fields and company.country_id:
            res['country_id'] = company.country_id.id
        return res

    @api.onchange('state_id')
    def _change_state_id(self):
        self.county_id = False
        self.district_id = False
        self.neighborhood_id = False

    # When you change the canton you must clean the other fields to avoid inconveniences
    @api.onchange('county_id')
    def _change_county_id(self):
        self.district_id = False
        self.neighborhood_id = False

    # When you change the district you must clean the other fields to avoid inconveniences
    @api.onchange('district_id')
    def _calculate_postal_code(self):
        if self.state_id.code and self.county_id.code and self.district_id.code:
            postal = str(self.state_id.code) + str(self.county_id.code) + str(self.district_id.code)
            self.zip = postal
        else:
            self.zip = False
        self.neighborhood_id = False

    @api.onchange('neighborhood_id')
    def _change_neighborhood_id(self):
        self.city = self.neighborhood_id.name

    @api.depends('partner_id', 'partner_has_quintil')
    def _compute_can_use_quintil(self):
        """Determina si se puede usar el campo quintil"""
        for record in self:
            record.can_use_quintil = not record.partner_has_quintil

    @staticmethod
    def _check_partner_quintil_status(partner):
        """
        Verifica si el cliente ya tiene quintil asignado y genera mensajes informativos
        """
        if not partner:
            return False, ""

        # Verificar si el partner ya tiene un quintil asignado
        if partner.quintil_id:
            message = f'''
            <div class="alert alert-info">
                <i class="fa fa-info-circle"></i> 
                <strong>Cliente con quintil existente:</strong><br/>
                El cliente <strong>{partner.name}</strong> ya tiene asignado el quintil: 
                <strong>{partner.quintil_id.name}</strong><br/>
                <em>El beneficio de quintil ya fue utilizado para este cliente.</em>
            </div>
            '''
            return True, message
        else:
            message = f'''
            <div class="alert alert-success">
                <i class="fa fa-check-circle"></i> 
                <strong>Cliente sin quintil:</strong><br/>
                El cliente <strong>{partner.name}</strong> no tiene quintil asignado.<br/>
                <em>Puede seleccionar un quintil para aplicar el beneficio.</em>
            </div>
            '''
            return False, message

    @api.onchange('smartolt_plan_id')
    def _compute_promotion_activate(self):
        """Verificador de Promociones Activadas"""
        active_promotions = self.env['subscription.promotion'].sudo().search([
            ('active', '=', True),
            ('is_currently_active', '=', True)
        ])
        self.promotion_activate = bool(active_promotions)

    @api.depends('promotion_id')
    def _compute_promotion_preview(self):
        """Calcular vista previa de descuentos - AHORA MUESTRA TODOS LOS DESCUENTOS AUTOMÁTICAMENTE"""
        for record in self:
            if not record.promotion_id:
                record.promotion_preview_text = ""
                continue

            promotion = record.promotion_id
            preview_lines = [f"🎯 Promoción seleccionada: {promotion.name}"]

            if promotion.description:
                preview_lines.append(f"📝 {promotion.description}")

            if promotion.month_free:
                preview_lines.append("🎁 Mes gratis aplicado - Primera facturación diferida")
            if promotion.promo_type == 'disc':
                # Mostrar TODOS los descuentos configurados en la promoción
                discount_data = [
                    (1, promotion.first_discount, 'Primer mes'),
                    (2, promotion.second_discount, 'Segundo mes'),
                    (3, promotion.third_discount, 'Tercer mes'),
                    (4, promotion.fourth_discount, 'Cuarto mes'),
                    (5, promotion.fifth_discount, 'Quinto mes'),
                    (6, promotion.sixth_discount, 'Sexto mes')
                ]

                active_discounts = []
                for month_num, discount, label in discount_data:
                    if discount > 0:
                        active_discounts.append(f"• {label}: {discount}% descuento")

                if active_discounts:
                    preview_lines.append("💰 Descuentos que se aplicarán:")
                    preview_lines.extend(active_discounts)
                else:
                    preview_lines.append("ℹ️ No hay descuentos configurados en esta promoción")

            # Información adicional de la promoción
            if promotion.date_from and promotion.date_end:
                preview_lines.append(f"📅 Vigencia: {promotion.date_from} al {promotion.date_end}")

            if promotion.max_usage > 0:
                remaining = promotion.max_usage - promotion.current_usage
                preview_lines.append(f"📊 Usos disponibles: {remaining} de {promotion.max_usage}")

            record.promotion_preview_text = '\n'.join(preview_lines)

    def action_search_partner(self):
        """Buscar cliente por VAT"""
        if not self.vat:
            raise UserError("Debe ingresar un identificación o nombre para buscar el cliente.")

        partner = self.env['res.partner'].search([('vat', '=', self.vat)], limit=1)
        if partner:
            self.partner_found_write(partner)
            contracts = self.env['sale.order'].search([('partner_id', '=', partner.id)])
            if len(contracts) > 0:
                self.has_contract = True
            else:
                self.has_contract = False
        else:
            # Cliente no encontrado
            self.write({
                'partner_found': False,
                'partner_not_found_message': '<div class="alert alert-warning"><i class="fa fa-exclamation-triangle"></i> <strong>Cliente no encontrado</strong><br/>Complete los datos del cliente y presione "Guardar Cliente".</div>',
                'partner_id': False,
                'partner_name': False,
                'partner_longitude': False,
                'partner_latitude': False,
                'country_id': self.env.company.country_id.id,
                'state_id': False,
                'city': False,
                'email': False,
                'phone': False,
                'mobile': False,
                'street': False,
                'street2': False,
                'zip': False,
                'identification_id': False,
                'quintil_user_id': False,
                'partner_has_quintil': False,
                'quintil_usage_message': '',
            })
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
            'context': self.env.context,
        }

    def partner_found_write(self, partner):
        # Cliente encontrado
        # partner.geo_localize()
        has_quintil, quintil_message = self._check_partner_quintil_status(partner)
        self.write({
            'partner_id': partner.id,
            'partner_name': partner.name,
            'partner_longitude': partner.partner_longitude,
            'partner_latitude': partner.partner_latitude,
            'country_id': partner.country_id.id,
            'country_code': partner.country_code,
            'state_id': partner.state_id.id,
            'city': partner.city,
            'email': partner.email,
            'phone': partner.phone,
            'mobile': partner.mobile,
            'street': partner.street,
            'street2': partner.street2,
            'zone_id': partner.zone_id.id,
            'zip': partner.zip,
            'identification_id': partner.identification_id,
            'vat': partner.vat,
            'quintil_user_id': partner.quintil_id,
            'partner_found': True,
            'partner_not_found_message': '<div class="alert alert-success"><i class="fa fa-check-circle"></i> <strong>Cliente encontrado:</strong> ' + partner.name + '</div>',
            'partner_has_quintil': has_quintil,
            'quintil_usage_message': quintil_message,
            'has_exoneration': partner.has_exoneration,
            'type_exoneration': partner.type_exoneration,
            'exoneration_number': partner.exoneration_number,
            'percentage_exoneration': partner.percentage_exoneration,
            'exoneration_article': partner.exoneration_article,
            'exoneration_incise': partner.exoneration_incise,
            'oficial_institution_id': partner.oficial_institution_id.id if partner.oficial_institution_id else False,
            'date_issue': partner.date_issue,
            'date_notification': partner.date_notification,
        })

    def action_save_new_partner(self):
        """Guardar nuevo cliente"""
        if not self.partner_name:
            raise UserError("El nombre del cliente es obligatorio.")

        if not self.vat:
            raise UserError("La identificación es obligatoria.")

        if not self.identification_id:
            raise UserError("El tipo de identificación es obligatorio.")

        # Verificar que no exista
        existing_partner = self.env['res.partner'].search([('vat', '=', self.vat)], limit=1)
        if existing_partner:
            raise UserError("Ya existe un cliente con esta identificación.")

        # Crear cliente
        partner_vals = {
            'name': self.partner_name,
            'vat': self.vat,
            'email': self.email,
            'phone': self.phone,
            'mobile': self.mobile,
            'street': self.street,
            'street2': self.street2,
            'zone_id': self.zone_id.id if self.zone_id else False,
            'city': self.city,
            'zip': self.zip,
            'country_id': self.country_id.id if self.country_id else False,
            'state_id': self.state_id.id if self.state_id else False,
            'customer_rank': 1,
            'partner_latitude': self.partner_latitude,
            'partner_longitude': self.partner_longitude,
            'identification_id': self.identification_id.id,
            'has_exoneration': self.has_exoneration,
            'type_exoneration': self.type_exoneration.id if self.type_exoneration else False,
            'exoneration_number': self.exoneration_number,
            'percentage_exoneration': self.percentage_exoneration,
            'exoneration_article': self.exoneration_article,
            'exoneration_incise': self.exoneration_incise,
            'oficial_institution_id': self.oficial_institution_id.id if self.oficial_institution_id else False,
            'date_issue': self.date_issue,
            'date_notification': self.date_notification,

        }

        partner = self.env['res.partner'].create(partner_vals)

        has_quintil, quintil_message = self._check_partner_quintil_status(partner)

        self.write({
            'partner_id': partner.id,
            'partner_found': True,
            'partner_not_found_message': '<div class="alert alert-success"><i class="fa fa-user-plus"></i> <strong>Cliente creado exitosamente:</strong> ' + partner.name + '</div>',
            'partner_has_quintil': has_quintil,
            'quintil_usage_message': quintil_message,
        })

        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
            'context': self.env.context,
        }

    def action_create_subscription(self):
        self.ensure_one()
        # Validaciones
        required_fields = {
            'smartolt_plan_id': 'Plan', 'plan_id': 'Plan recurrente',
            'payment_term_id': 'Términos de pago', 'start_date': 'Fecha de inicio',
            'next_invoice_date': 'Fecha de próxima factura', 'customer_type': 'Tipo cliente'
        }
        for field, label in required_fields.items():
            if not getattr(self, field):
                raise ValidationError(f"El campo '{label}' es obligatorio.")

        if self.quintil_flag and self.partner_has_quintil:
            raise ValidationError("Este cliente ya tiene un quintil asignado. No se puede asignar otro quintil.")

        # Validación de promoción simplificada
        if self.promotion_id:
            # Validar que la promoción esté activa y vigente
            if not self.promotion_id.active or not self.promotion_id.is_currently_active:
                raise ValidationError("La promoción seleccionada no está activa o vigente.")

            # Verificar disponibilidad de la promoción
            available, message = self.promotion_id.check_promotion_availability(self.promotion_id.id)
            if not available:
                raise ValidationError(f"La promoción no está disponible: {message}")

        # Buscar o crear cliente
        partner = self.env['res.partner'].search([('vat', '=', self.vat)], limit=1)
        if not partner:
            partner_vals = {
                'name': self.partner_name,
                'vat': self.vat,
                'email': self.email,
                'phone': self.phone,
                'street': self.street,
                'street2': self.street2,
                'zone_id': self.zone_id.id if self.zone_id else False,
                'city': self.city,
                'country_id': self.country_id.id,
                'state_id': self.state_id.id,
                'county_id': self.county_id.id,
                'district_id': self.district_id.id,
                'neighborhood_id': self.neighborhood_id.id,
                'zip': self.zip,
                'identification_id': self.identification_id.id,
                'customer_rank': 1,
                'partner_latitude': self.partner_latitude,
                'partner_longitude': self.partner_longitude,
            }
            partner = self.env['res.partner'].create(partner_vals)
        # partner.geo_localize()
        # Crear la suscripción con promoción aplicada COMPLETAMENTE
        #hay que preguntar si el plan es solotv con la casilla booleana y poner el plan_type correcto
        subscription_vals = {
            'partner_id': partner.id,
            'contract_date': fields.Date.today(),
            'date_order': fields.Date.today(),
            'plan_id': self.plan_id.id,
            'payment_term_id': self.payment_term_id.id,
            'next_invoice_date': self.start_date + relativedelta(months=1),
            'start_date': self.start_date,
            'plan_type': self.plan_type,
            'subsidy_months': 0,
            'contract_number': self.env['ir.sequence'].next_by_code('sale.order.sequence') or '-',
            'customer_type': self.customer_type,
            'type_contract': self.type_contract,
            'quintil_flag': self.quintil_flag,
            'sale_plan_id': self.smartolt_plan_id.id,
            'subscription_state': '9_to_install',
            'user_id': self.user_id.id,

        }

        # self.geo_localize()
        subscription_vals.update({
            'street': self.street,
            'street2': self.street2,
            'city': self.city,
            'zip': self.zip,
            'country_id': self.country_id.id,
            'state_id': self.state_id.id,
            'county_id': self.county_id.id,
            'neighborhood_id': self.neighborhood_id.id,
            'district_id': self.district_id.id,
            'partner_latitude': self.partner_latitude,
            'partner_longitude': self.partner_longitude,
        })

        order_lines_vals = self.env['sale.order']._create_order_line(self.smartolt_plan_id, self.plan_type,
                                                                     self.quintil_flag)
        if order_lines_vals:
            subscription_vals.update({
                'order_line': order_lines_vals,
            })

        # Agregar campos de promoción - AHORA SE APLICAN TODOS LOS MESES AUTOMÁTICAMENTE
        if self.promotion_id:
            subscription_vals.update({
                'promotion_id': self.promotion_id.id,
            })

        subscription = self.env['sale.order'].create(subscription_vals)

        # Confirmar el pedido
        if not subscription.quintil_flag and subscription.state != 'sale':
            try:
                subscription.action_confirm()
                if 'invoice_status' in subscription._fields:
                    subscription.write({'invoice_status': 'no'})
                subscription.message_post(
                    body="💡 Suscripción confirmada automáticamente (sin quintil)."
                )
                subscription.subscription_state = '9_to_install'
            except Exception as e:
                _logger.warning("No se pudo confirmar la suscripción %s: %s", subscription.name, e)

        # Mensaje de éxito con información de la promoción
        success_message = '🟢 Suscripción creada correctamente. ' + subscription.contract_number
        if self.promotion_id:
            success_message += f' Con promoción: {self.promotion_id.name}'

        if not subscription.location_id:
            vals = {'name': subscription.contract_number,
                    'parent_id': subscription.partner_id.id,
                    'type': 'other',
                    'street': self.street,
                    'street2': self.street2,
                    'zip': self.zip,
                    'country_id': self.country_id.id,
                    'county_id': self.county_id.id,
                    'district_id': self.district_id.id,
                    'neighborhood_id': self.neighborhood_id.id,
                    'partner_latitude': self.partner_latitude,
                    'partner_longitude': self.partner_longitude, }
            location = self.env['res.partner'].create(vals)
            subscription.location_id = location.id
        else:
            vals = {'name': subscription.contract_number,
                    'parent_id': subscription.partner_id.id,
                    'type': 'other',
                    'street': self.street,
                    'street2': self.street2,
                    'zip': self.zip,
                    'country_id': self.country_id.id,
                    'county_id': self.county_id.id,
                    'district_id': self.district_id.id,
                    'neighborhood_id': self.neighborhood_id.id,
                    'partner_latitude': self.partner_latitude,
                    'partner_longitude': self.partner_longitude, }
            subscription.location_id.write(vals)


        self.env['bus.bus']._sendone(
            self.env.user.partner_id,
            'simple_notification',
                {
                    'title': 'Sincronización completada',
                    'message': success_message,
                    'sticky': False,
                    'type': 'success',
                }
            )
        return {'type': 'ir.actions.act_window_close'}


    def geo_localize(self):
        street = self.street
        zip_str = self.zip
        city = self.city
        state = self.state_id.name
        country = self.country_id.name
        geo_obj = self.env['base.geocoder']
        search = geo_obj.geo_query_address(street=street, zip=zip_str, city=city, state=state, country=country)
        result = geo_obj.geo_find(search, force_country=country)
        if result is None:
            search = geo_obj.geo_query_address(city=city, state=state, country=country)
            result = geo_obj.geo_find(search, force_country=country)
            if result:
                self.partner_latitude = float(result[0])
                self.partner_longitude = float(result[1])
        else:
            self.partner_latitude = float(result[0])
            self.partner_longitude = float(result[1])
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
            'context': self.env.context,
        }
