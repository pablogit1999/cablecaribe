# models/subscription_quick_create.py
from dateutil.relativedelta import relativedelta

from odoo import models, fields, api
from odoo.exceptions import ValidationError, UserError


class SubscriptionQuickCreate(models.TransientModel):
    _name = "subscription.quick.create"
    _description = "Creación rápida de suscripción con cliente"
    _rec_name = 'vat'

    # Datos del cliente
    # name = fields.Char(string="Venta", default='Venta plan')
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

    country_id = fields.Many2one('res.country', string='País', ondelete='restrict')
    country_code = fields.Char(related='country_id.code', string="Código País")
    partner_latitude = fields.Float(string='Latitud', digits=(10, 7))
    partner_longitude = fields.Float(string='Longitud', digits=(10, 7))
    email = fields.Char(string='Email')
    phone = fields.Char(string='Teléfono', unaccent=False)
    mobile = fields.Char(string='Celular', unaccent=False)
    identification_id = fields.Many2one('identification.type', string='Tipo Identificación')
    quintil_user_id = fields.Many2one('cable.caribe.quintil', string='Quintil')
    plan_id = fields.Many2one(
        comodel_name='sale.subscription.plan', string="Plan recurrente",
        default=lambda self: self.env['sale.subscription.plan'].search([('name', '=', 'Mensual')], limit=1).id or False)
    plan_isp_id = fields.Many2one(
        comodel_name='smartolt.plan',
        string="Plan",
        required=False,
    )
    plan_id_name = fields.Char(string='Nombre del Plan', related='plan_isp_id.name', store=False)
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
    start_date = fields.Date(string="Fecha de inicio", default=fields.Date.today)
    next_invoice_date = fields.Date(string="Fecha de la siguiente factura", default=fields.Date.today)
    quintil_flag = fields.Boolean(
        string='Aplica quintil?',
        required=False)
    quintil_id = fields.Many2one(
        comodel_name='cable.caribe.quintil',
        string='Quintil',
        required=False)
    courtesy = fields.Boolean(string='Como cortesía')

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
        domain=[('activation', '=', True), ('is_currently_active', '=', True)]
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
    courtesy_percentage = fields.Float(string='% descuento', default=100.00)

    @api.constrains('courtesy_percentage')
    def _check_courtesy_percentage_range(self):
        for rec in self:
            if rec.courtesy_percentage < 0 or rec.courtesy_percentage > 100:
                raise ValidationError("El porcentaje debe estar entre 0 y 100.")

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

    @api.onchange('plan_id')
    def _compute_promotion_activate(self):
        """Verificador de Promociones Activadas"""
        active_promotions = self.env['subscription.promotion'].sudo().search([
            ('activation', '=', True),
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
            else:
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
        else:
            # Cliente no encontrado
            self.write({
                'partner_found': False,
                'partner_not_found_message': '<div class="alert alert-warning"><i class="fa fa-exclamation-triangle"></i> <strong>Cliente no encontrado</strong><br/>Complete los datos del cliente y presione "Guardar Cliente".</div>',
                'partner_id': False,
                'partner_name': False,
                'partner_longitude': False,
                'partner_latitude': False,
                'country_id': False,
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
            'target': 'current',
            'context': self.env.context,
        }

    def partner_found_write(self, partner):
        # Cliente encontrado
        partner.geo_localize()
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
            'zip': partner.zip,
            'identification_id': partner.identification_id,
            'vat': partner.vat,
            # 'quintil_user_id': partner.quintil_id,
            'partner_found': True,
            'partner_not_found_message': '<div class="alert alert-success"><i class="fa fa-check-circle"></i> <strong>Cliente encontrado:</strong> ' + partner.name + '</div>',
            'partner_has_quintil': has_quintil,
            'quintil_usage_message': quintil_message,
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
            'city': self.city,
            'zip': self.zip,
            'country_id': self.country_id.id if self.country_id else False,
            'state_id': self.state_id.id if self.state_id else False,
            'customer_rank': 1,
            'partner_latitude': self.partner_latitude,
            'partner_longitude': self.partner_longitude,
            'identification_id': self.identification_id.id,
            'quintil_id': self.quintil_user_id.id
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
        # 1. Validaciones
        required_fields = {
            'plan_isp_id': 'Plan', 'plan_id': 'Plan recurrente',
            'payment_term_id': 'Términos de pago', 'start_date': 'Fecha de inicio',
            'next_invoice_date': 'Fecha de próxima factura', 'customer_type': 'Tipo cliente'
        }
        for field, label in required_fields.items():
            if not getattr(self, field):
                raise ValidationError(f"El campo '{label}' es obligatorio.")

        # if self.quintil_flag and not self.quintil_id:
        #     raise ValidationError("El campo 'Quintil' es obligatorio cuando la opción 'Quintil' está activada.")

        # Validar que el cliente no tenga ya un quintil si se está intentando asignar uno nuevo
        # if self.quintil_flag and self.quintil_id and self.partner_has_quintil:
        if self.quintil_flag and self.partner_has_quintil:
            raise ValidationError("Este cliente ya tiene un quintil asignado. No se puede asignar otro quintil.")

        # Validación de promoción simplificada
        if self.promotion_id:
            # Validar que la promoción esté activa y vigente
            if not self.promotion_id.activation or not self.promotion_id.is_currently_active:
                raise ValidationError("La promoción seleccionada no está activa o vigente.")

            # Verificar disponibilidad de la promoción
            available, message = self.promotion_id.check_promotion_availability(self.promotion_id.id)
            if not available:
                raise ValidationError(f"La promoción no está disponible: {message}")

        # 2. Buscar o crear cliente
        partner = self.env['res.partner'].search([('vat', '=', self.vat)], limit=1)
        if not partner:
            partner_vals = {
                'name': self.partner_name,
                'vat': self.vat,
                'email': self.email,
                'phone': self.phone,
                'street': self.street,
                'street2': self.street2,
                'city': self.city,
                'country_id': self.country_id.id,
                'identification_id': self.identification_id.id,
                'state_id': self.state_id.id,
                'customer_rank': 1,
                'partner_latitude': self.partner_latitude,
                'partner_longitude': self.partner_longitude,
            }
            partner = self.env['res.partner'].create(partner_vals)
        # asignar quintil al cliente si se seleccionó uno nuevo
        # if self.quintil_flag and self.quintil_id and not self.partner_has_quintil:
        #     partner.write({
        #         'quintil_id': self.quintil_id.id
        #     })

        # 3. Preparar líneas de pedido
        order_lines_vals = []
        # quintil = self.quintil_id.amount if self.quintil_flag else 0.0
        product_id = self.env['product.product'].search([('name', '=', self.plan_isp_id.name)], limit=1)
        tax_911 = self.env['product.product'].search([('default_code', '=', '99')], limit=1)
        tax_red_cross = self.env['product.product'].search([('default_code', '=', '02')], limit=1)

        tax_rate = product_id.taxes_id[:1].amount if product_id.taxes_id else 0

        # 4. Cálculo del precio del producto principal
        amount = self.plan_isp_id.amount
        amount_duo = self.plan_isp_id.amount_duo

        internet_percent = self.plan_isp_id.internet_percent
        sop_percent = self.plan_isp_id.sop_percent
        internet_percent_duo = self.plan_isp_id.internet_percent_duo
        sop_percent_duo = self.plan_isp_id.sop_percent_duo

        tax = 1 + (tax_rate / 100)
        sop_amount = amount * (sop_percent / 100.0)
        base_amount = amount - quintil - sop_amount
        internet_amount = base_amount * (internet_percent / 100.0) / tax
        tv_amount = base_amount * (self.plan_isp_id.tv_percent / 100.0) / tax
        plan_amount = tv_amount + internet_amount
        amount_911 = internet_amount * (tax_911.list_price if tax_911 else 0.0) / 100
        amount_red_cross = internet_amount * (tax_red_cross.list_price if tax_red_cross else 0.0) / 100

        sop_amount_duo = amount_duo * (sop_percent_duo / 100.0)
        base_amount_duo = amount_duo - quintil - sop_amount_duo
        internet_amount_duo = base_amount_duo * (internet_percent_duo / 100.0) / tax
        tv_amount_duo = base_amount_duo * (self.plan_isp_id.tv_percent_duo / 100.0) / tax
        plan_amount_duo = tv_amount_duo + internet_amount_duo
        amount_911_duo = internet_amount_duo * (tax_911.list_price if tax_911 else 0.0) / 100
        amount_red_cross_duo = internet_amount_duo * (tax_red_cross.list_price if tax_red_cross else 0.0) / 100

        plan_type_search = self.env['smartolt.plan'].search([('name', '=', self.plan_isp_id.name)])
        if plan_type_search.name == 'Plan SOLOTV':
            plan_type_selected = 'tv'
        else:
            plan_type_selected = self.plan_type

        if plan_type_selected == 'duo':
            final_price_unit = plan_amount_duo
        else:
            final_price_unit = plan_amount

        # 5. Línea del producto principal
        order_lines_vals.append((0, 0, {
            'product_id': product_id.id,
            'name': product_id.name,
            'product_uom_qty': 1,
            'price_unit': final_price_unit,
        }))

        # 6. Línea de instalación
        product_install = self.env['product.product'].search([('default_code', '=', 'SOPORTE')], limit=1)
        if plan_type_selected == 'tv':
            sop_price_unit = sop_amount / tax
        elif plan_type_selected == 'simple':
            sop_price_unit = sop_amount / tax
        else:
            sop_price_unit = sop_amount_duo / tax
        if product_install:
            order_lines_vals.append((0, 0, {
                'product_id': product_install.id,
                'name': product_install.name,
                'product_uom_qty': 1,
                'price_unit': sop_price_unit,
            }))

        # 7. Líneas de impuestos adicionales
        if plan_type_selected != 'tv':
            for code in ['02', '99']:
                if code == '99':
                    if plan_type_selected == 'simple':
                        amount = amount_911
                    else:
                        amount = amount_911_duo
                else:
                    if plan_type_selected == 'simple':
                        amount = amount_red_cross
                    else:
                        amount = amount_red_cross_duo
                tax_product = self.env['product.product'].search([('default_code', '=', code)], limit=1)
                if tax_product:
                    order_lines_vals.append((0, 0, {
                        'product_id': tax_product.id,
                        'name': tax_product.name,
                        'product_uom_qty': 1,
                        'price_unit': amount,
                    }))

        # 8. Crear la suscripción con promoción aplicada COMPLETAMENTE
        subscription_vals = {
            'partner_id': partner.id,
            'date_order': fields.Date.today(),
            'plan_id': self.plan_id.id,
            'payment_term_id': self.payment_term_id.id,
            'next_invoice_date': self.start_date + relativedelta(months=1),
            'start_date': self.start_date,
            'price_internet': internet_amount if plan_type_selected == 'simple' or plan_type_selected == 'tv' else internet_amount_duo,
            'plan_type': plan_type_selected,
            'price_tv': tv_amount if plan_type_selected == 'simple' or plan_type_selected == 'tv' else tv_amount_duo,
            'subsidy_months': 0,
            'contract_number': self.env['ir.sequence'].next_by_code('sale.order.sequence') or '-',
            'customer_type': self.customer_type,
            'type_contract': self.type_contract,
            'quintil_flag': self.quintil_flag,
            'quintil_id': self.quintil_id.id if self.quintil_flag else False,
            'sale_plan_id': self.plan_isp_id.id,
            'order_line': order_lines_vals,
            'courtesy': self.courtesy,
            'courtesy_percentage': self.courtesy_percentage,
            'subscription_state': '9_to_install'
        }

        # Agregar campos de promoción - AHORA SE APLICAN TODOS LOS MESES AUTOMÁTICAMENTE
        if self.promotion_id:
            subscription_vals.update({
                'promotion_id': self.promotion_id.id,
                'promotion_month_to_apply': 'sixth_discount',
                'promotion_is_free_month': self.promotion_id.month_free,
            })

        subscription = self.env['sale.order'].create(subscription_vals)

        # 9. Confirmar el pedido
        if subscription.state != 'sale':
            subscription.action_confirm()

        # Mensaje de éxito con información de la promoción
        success_message = '🟢 Suscripción creada correctamente.'
        if self.promotion_id:
            success_message += f' Con promoción: {self.promotion_id.name}'
        if self.quintil_flag and self.quintil_id:
            success_message += f' Con quintil: {self.quintil_id.name} (asignado al cliente)'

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
        # action = self.env.ref('sale_subscription_isp.action_salespeople_orders').read()[0]
        # action['target'] = 'main'
        # return action

        action = self.env.ref('sale_subscription_isp.menu_subscription_creator_action')
        return action.read()[0]
