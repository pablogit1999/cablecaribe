# models/subscription_quick_create.py
from dateutil.relativedelta import relativedelta

from odoo import models, fields, api
from odoo.exceptions import ValidationError, UserError


class SubscriptionQuickCreate(models.TransientModel):
    _name = "subscription.quick.create"
    _description = "Creación rápida de suscripción con cliente"

    # Datos del cliente
    partner_name = fields.Char(string="Nombre del Cliente", required=False)
    partner_id = fields.Many2one(comodel_name='res.partner', string="Cliente")
    vat = fields.Char(string='Tax ID', index=True,
                      help="The Tax Identification Number. Values here will be validated based on the country format. You can use '/' to indicate that the partner is not subject to tax.")
    street = fields.Char()
    street2 = fields.Char()
    zip = fields.Char(change_default=True)
    city = fields.Char()
    state_id = fields.Many2one("res.country.state", string='State', ondelete='restrict',
                               domain="[('country_id', '=?', country_id)]")
    country_id = fields.Many2one('res.country', string='Country', ondelete='restrict')
    country_code = fields.Char(related='country_id.code', string="Country Code")
    partner_latitude = fields.Float(string='Geo Latitude', digits=(10, 7))
    partner_longitude = fields.Float(string='Geo Longitude', digits=(10, 7))
    email = fields.Char()
    phone = fields.Char(unaccent=False)
    mobile = fields.Char(unaccent=False)
    plan_id = fields.Many2one(
        comodel_name='sale.subscription.plan', string="Plan recurrente",
        default=lambda self: self.env['sale.subscription.plan'].search([('name', '=', 'Mensual')], limit=1).id or False)
    plan_type = fields.Selection(
        string='Tipo plan',
        selection=[('simple', 'Internet'),
                   ('duo', 'Internet + CATV'),
                   ('tv', 'CATV'), ],
        required=False, )
    payment_term_id = fields.Many2one(
        comodel_name='account.payment.term', string="Términos de pago",
        default=lambda self: self.env['account.payment.term'].search([('name', '=', 'Pago inmediato')],
                                                                     limit=1).id or False)
    plan_isp_id = fields.Many2one(
        comodel_name='cc.isp.plan',
        string="Plan",
        required=False,
    )
    start_date = fields.Date(string="Fecha de inicio", default=fields.Date.today)
    next_invoice_date = fields.Date(string="Fecha de la siguiente factura", default=fields.Date.today)
    quintil_flag = fields.Boolean(
        string='Tiene quintil?',
        required=False)
    quintil_id = fields.Many2one(
        comodel_name='cc.isp.quintil',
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

    # CAMPOS DE PROMOCIÓN ACTUALIZADOS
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
    month_to_apply = fields.Selection(
        selection=[
            ('first_discount', 'Primer mes'),
            ('second_discount', 'Segundo mes'),
            ('third_discount', 'Tercer mes'),
            ('fourth_discount', 'Cuarto mes'),
            ('fifth_discount', 'Quinto mes'),
            ('sixth_discount', 'Sexto mes')
        ],
        string="Mes a Aplicar",
        help="Seleccione hasta qué mes desea aplicar el descuento"
    )

    # Campos informativos de promoción
    promotion_preview_text = fields.Text(
        string="Vista previa de descuentos",
        compute="_compute_promotion_preview",
        help="Muestra los descuentos que se aplicarán"
    )

    # Control simple
    partner_found = fields.Boolean(string="Cliente encontrado", default=False)
    partner_not_found_message = fields.Html(string="Mensaje", readonly=True)

    @api.onchange('plan_id')
    def _compute_promotion_activate(self):
        """Verificador de Promociones Activadas"""
        active_promotions = self.env['subscription.promotion'].sudo().search([
            ('activation', '=', True),
            ('is_currently_active', '=', True)
        ])
        self.promotion_activate = bool(active_promotions)

    @api.depends('promotion_id', 'month_to_apply')
    def _compute_promotion_preview(self):
        """Calcular vista previa de descuentos"""
        for record in self:
            if not record.promotion_id:
                record.promotion_preview_text = ""
                continue

            promotion = record.promotion_id
            preview_lines = []

            if promotion.month_free:
                preview_lines.append("✓ Mes gratis aplicado - Primer facturación diferida")
            else:
                # Mostrar descuentos según el mes seleccionado
                month_mapping = {
                    'first_discount': [(1, promotion.first_discount, 'Primer mes')],
                    'second_discount': [
                        (1, promotion.first_discount, 'Primer mes'),
                        (2, promotion.second_discount, 'Segundo mes')
                    ],
                    'third_discount': [
                        (1, promotion.first_discount, 'Primer mes'),
                        (2, promotion.second_discount, 'Segundo mes'),
                        (3, promotion.third_discount, 'Tercer mes')
                    ],
                    'fourth_discount': [
                        (1, promotion.first_discount, 'Primer mes'),
                        (2, promotion.second_discount, 'Segundo mes'),
                        (3, promotion.third_discount, 'Tercer mes'),
                        (4, promotion.fourth_discount, 'Cuarto mes')
                    ],
                    'fifth_discount': [
                        (1, promotion.first_discount, 'Primer mes'),
                        (2, promotion.second_discount, 'Segundo mes'),
                        (3, promotion.third_discount, 'Tercer mes'),
                        (4, promotion.fourth_discount, 'Cuarto mes'),
                        (5, promotion.fifth_discount, 'Quinto mes')
                    ],
                    'sixth_discount': [
                        (1, promotion.first_discount, 'Primer mes'),
                        (2, promotion.second_discount, 'Segundo mes'),
                        (3, promotion.third_discount, 'Tercer mes'),
                        (4, promotion.fourth_discount, 'Cuarto mes'),
                        (5, promotion.fifth_discount, 'Quinto mes'),
                        (6, promotion.sixth_discount, 'Sexto mes')
                    ]
                }

                if record.month_to_apply and record.month_to_apply in month_mapping:
                    for month_num, discount, label in month_mapping[record.month_to_apply]:
                        if discount > 0:
                            preview_lines.append(f"• {label}: {discount}% descuento")

            record.promotion_preview_text = '\n'.join(preview_lines) if preview_lines else "No se aplicarán descuentos"

    @api.onchange('promotion_id')
    def _onchange_promotion_id(self):
        """Limpiar selección de mes cuando se cambia promoción"""
        if self.promotion_id and self.promotion_id.month_free:
            self.month_to_apply = False
        elif not self.promotion_id:
            self.month_to_apply = False

    def action_create_subscription(self):
        self.ensure_one()

        # 1. Validaciones
        required_fields = {
            'plan_isp_id': 'Plan', 'plan_type': 'Tipo de plan', 'plan_id': 'Plan recurrente',
            'payment_term_id': 'Términos de pago', 'start_date': 'Fecha de inicio',
            'next_invoice_date': 'Fecha de próxima factura', 'customer_type': 'Tipo cliente'
        }
        for field, label in required_fields.items():
            if not getattr(self, field):
                raise ValidationError(f"El campo '{label}' es obligatorio.")

        if self.quintil_flag and not self.quintil_id:
            raise ValidationError("El campo 'Quintil' es obligatorio cuando la opción 'Quintil' está activada.")

        # Validación de promoción
        if self.promotion_id:
            if not self.promotion_id.month_free and not self.month_to_apply:
                raise ValidationError("Debe seleccionar hasta qué mes aplicar la promoción.")

            # Validar que la promoción esté activa y vigente
            if not self.promotion_id.activation or not self.promotion_id.is_currently_active:
                raise ValidationError("La promoción seleccionada no está activa o vigente.")

        # 2. Buscar o crear cliente
        partner = self.env['res.partner'].search([('vat', '=', self.vat)], limit=1)
        if not partner:
            partner_vals = {
                'name': self.partner_name, 'vat': self.vat, 'email': self.email,
                'phone': self.phone, 'street': self.street, 'street2': self.street2,
                'city': self.city, 'country_id': self.country_id.id,
                'state_id': self.state_id.id, 'customer_rank': 1,
                'partner_latitude': self.partner_latitude,
                'partner_longitude': self.partner_longitude,
            }
            partner = self.env['res.partner'].create(partner_vals)

        # 3. Preparar líneas de pedido
        order_lines_vals = []
        quintil = self.quintil_id.amount if self.quintil_flag else 0.0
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

        if self.plan_type == 'duo':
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
        if self.plan_type == 'tv':
            sop_price_unit = sop_amount / tax
        elif self.plan_type == 'simple':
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
        if self.plan_type != 'tv':
            for code in ['02', '99']:
                if code == '99':
                    if self.plan_type == 'simple':
                        amount = amount_911
                    else:
                        amount = amount_911_duo
                else:
                    if self.plan_type == 'simple':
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

        # 8. Crear la suscripción con promoción aplicada
        subscription_vals = {
            'partner_id': partner.id,
            'date_order': fields.Date.today(),
            'plan_id': self.plan_id.id,
            'payment_term_id': self.payment_term_id.id,
            'next_invoice_date': self.start_date + relativedelta(months=1),
            'start_date': self.start_date,
            #revisar error me esta trayendo el de simple
            'price_internet': internet_amount if self.plan_type == 'simple' else internet_amount_duo,
            #no se estaba pasando el tipo de plan
            'plan_type': self.plan_type,
            'price_tv': tv_amount if self.plan_type == 'simple' else tv_amount_duo,
            'subsidy_months': 0,
            'contract_number': self.env['ir.sequence'].next_by_code('sale.order.sequence') or '-',
            'customer_type': self.customer_type,
            'quintil_flag': self.quintil_flag,
            'quintil_id': self.quintil_id.id if self.quintil_flag else False,
            'sale_plan_id': self.plan_isp_id.id,
            'order_line': order_lines_vals,
            'courtesy': self.courtesy,
        }

        # Agregar campos de promoción si aplica
        if self.promotion_id:
            subscription_vals.update({
                'promotion_id': self.promotion_id.id,
                'promotion_month_to_apply': self.month_to_apply,
                'promotion_is_free_month': self.promotion_id.month_free,
            })

        subscription = self.env['sale.order'].create(subscription_vals)

        # 9. Confirmar el pedido
        if subscription.state != 'sale':
            subscription.action_confirm()

        self.env['bus.bus']._sendone(
            self.env.user.partner_id,
            'simple_notification',
            {
                'title': 'Sincronización completada',
                'message': '🟢 Suscripción creada correctamente.',
                'sticky': False,
                'type': 'success',
            }
        )

        action = self.env.ref('sales_subscription_vendors.action_salespeople_orders').read()[0]
        action['target'] = 'main'
        return action

    # @api.onchange('vat')
    # def onchange_vat(self):
    #     if self.vat:
    #         partner_id = self.env['res.partner'].search([('vat', '=', self.vat)])
    #         if partner_id:
    #             partner_id.geo_localize()
    #             self.partner_id = partner_id
    #             self.partner_name = partner_id.name
    #             self.partner_longitude = partner_id.partner_longitude
    #             self.partner_latitude = partner_id.partner_latitude
    #             self.country_id = partner_id.country_id
    #             self.country_code = partner_id.country_code
    #             self.state_id = partner_id.state_id
    #             self.city = partner_id.city
    #             self.email = partner_id.email
    #             self.phone = partner_id.phone
    #             self.mobile = partner_id.mobile
    #             self.street = partner_id.street
    #             self.street2 = partner_id.street2
    #             self.zip = partner_id.zip

    def action_search_partner(self):
        """Buscar cliente por VAT"""
        if not self.vat:
            raise UserError("Debe ingresar un Tax ID para buscar el cliente.")

        partner = self.env['res.partner'].search([('vat', '=', self.vat)], limit=1)

        if partner:
            # Cliente encontrado
            partner.geo_localize()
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
                'partner_found': True,
                'partner_not_found_message': '<div class="alert alert-success"><i class="fa fa-check-circle"></i> <strong>Cliente encontrado:</strong> ' + partner.name + '</div>'
            })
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
            })
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
            'context': self.env.context,
        }

    def action_save_new_partner(self):
        """Guardar nuevo cliente"""
        if not self.partner_name:
            raise UserError("El nombre del cliente es obligatorio.")

        if not self.vat:
            raise UserError("El Tax ID es obligatorio.")

        # Verificar que no exista
        existing_partner = self.env['res.partner'].search([('vat', '=', self.vat)], limit=1)
        if existing_partner:
            raise UserError("Ya existe un cliente con este Tax ID.")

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
        }

        partner = self.env['res.partner'].create(partner_vals)

        self.write({
            'partner_id': partner.id,
            'partner_found': True,
            'partner_not_found_message': '<div class="alert alert-success"><i class="fa fa-user-plus"></i> <strong>Cliente creado exitosamente:</strong> ' + partner.name + '</div>'
        })

        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
            'context': self.env.context,
        }
