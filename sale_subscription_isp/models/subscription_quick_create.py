# models/subscription_quick_create.py
from dateutil.relativedelta import relativedelta

from addons.cablecaribe.import_data.sale.sale import contract_id
from odoo import models, fields, api
from odoo.exceptions import ValidationError
from odoo.exceptions import UserError


class SubscriptionQuickCreate(models.TransientModel):
    _name = "subscription.quick.create"
    _description = "Creación rápida de suscripción con cliente"

    # Datos del cliente
    partner_name = fields.Char(string="Nombre del Cliente", required=True)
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
    plan_id = fields.Many2one('sale.subscription.plan', string="Plan recurrente", default=lambda self: self.env['sale.subscription.plan'].search([('name', '=', 'Mensual')], limit=1).id or False)
    plan_type = fields.Selection(
        string='Tipo plan',
        selection=[('simple', 'Internet'),
                   ('duo', 'Internet + CATV'),
                   ('tv', 'CATV'), ],
        required=False, )
    payment_term_id = fields.Many2one('account.payment.term', string="Términos de pago", default=lambda self: self.env['account.payment.term'].search([('name', '=', 'Pago inmediato')], limit=1).id or False)

    # Datos de la suscripción
    #TODO PREGUNTAR LA CATEGORIA "PLAN" NO EXISTE
    #TODO ESTA POR ALL ADICIONAL EL FILTRO ES POR "Producto de suscripción"
    product_id = fields.Many2one(
        comodel_name='product.product',
        string="Producto de suscripción",
        required=True,
        domain=[('recurring_invoice', '=', True)]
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

    #NUEVA VARIABLE
    customer_type = fields.Selection([
        ('corporate', 'Corporativo'),
        ('residential', 'Residencial'),
        ('standard', 'Normal'),
        ('other', 'Otro'),
    ], string='Tipo cliente', default='standard')

    def action_create_subscription(self):
        self.ensure_one()

        #1. Validaciones
        required_fields = {
            'product_id': 'Producto', 'plan_type': 'Tipo de plan', 'plan_id': 'Plan',
            'payment_term_id': 'Términos de pago', 'start_date': 'Fecha de inicio',
            'next_invoice_date': 'Fecha de próxima factura', 'customer_type': 'Tipo cliente'
        }
        for field, label in required_fields.items():
            if not getattr(self, field):
                raise ValidationError(f"El campo '{label}' es obligatorio.")

        if self.quintil_flag and not self.quintil_id:
            raise ValidationError("El campo 'Quintil' es obligatorio cuando la opción 'Quintil' está activada.")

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
        plan_isp_id = self.env['cc.isp.plan'].search([('name', '=', self.product_id.name)], limit=1)

        #4. Cálculo del precio del producto principal
        if self.plan_type == 'simple':
            plan_amount = plan_isp_id.amount
        elif self.plan_type == 'duo':
            plan_amount = plan_isp_id.amount_duo
        else:
            plan_amount = plan_isp_id.amount

        quintil_amount = self.quintil_id.amount if self.quintil_flag else 0.00
        tax_product = 1 + (self.product_id.taxes_id[0].amount / 100 if self.product_id.taxes_id else 0)

        tv_amount = (plan_amount * plan_isp_id.tv_percent / 100) / tax_product
        sop_amount = 0.0 if self.courtesy else (plan_amount * plan_isp_id.sop_percent / 100) / tax_product
        internet_amount = ((plan_amount * plan_isp_id.internet_percent / 100) / tax_product) - quintil_amount

        final_price_unit = tv_amount + sop_amount + internet_amount

        #5. Línea del producto principal
        order_lines_vals.append((0, 0, {
            'product_id': self.product_id.id,
            'name': self.product_id.name,
            'product_uom_qty': 1,
            'price_unit': final_price_unit,
        }))

        #6. Línea de instalación si no es cortesía
        if not self.courtesy:
            product_install = self.env['product.product'].search([('default_code', '=', 'SOPORTE')], limit=1)
            percent_price = final_price_unit * (plan_isp_id.sop_percent / 100)
            if product_install:
                order_lines_vals.append((0, 0, {
                    'product_id': product_install.id,
                    'name': product_install.name,
                    'product_uom_qty': 1,
                    'price_unit': percent_price,
                }))

        #7. Líneas de impuestos adicionales
        if self.plan_type != 'tv':
            internet_without_iva_duo = internet_amount * (1 - (tax_product / 100))
            for code in ['02', '99']:
                tax_product = self.env['product.product'].search([('default_code', '=', code)], limit=1)
                if tax_product:
                    order_lines_vals.append((0, 0, {
                        'product_id': tax_product.id,
                        'name': tax_product.name,
                        'product_uom_qty': 1,
                        'price_unit': internet_without_iva_duo * tax_product.list_price /100,
                    }))

        # 8. Crear la suscripción con todas sus líneas de una vez
        #IMPORTANT AQUÏ SE HACE UNA SOLA CREACIÓN DEBIDO A QUE AL HACERLO POR SEPARADO PROVOCA QUE EL CAMPO COMPUTADO DE PRICE_UNIT SE EJECUTE SIEMPRE Y PONE EL VALOR DEL PRODUCTO
        subscription = self.env['sale.order'].create({
            'partner_id': partner.id,
            'date_order': fields.Date.today(),
            'plan_id': self.plan_id.id,
            'payment_term_id': self.payment_term_id.id,
            'next_invoice_date': self.start_date + relativedelta(months=1),
            'start_date': self.start_date,
            'price_internet': internet_amount,
            'price_tv': tv_amount,
            'subsidy_months':0,
            'contract_id': self.env['ir.sequence'].next_by_code('sale.order.sequence') or '-',
            'customer_type': self.customer_type,
            'quintil_flag': self.quintil_flag,
            'quintil_id': self.quintil_id.id,
            'sale_plan_id': plan_isp_id.id,
            'order_line': order_lines_vals,
        })

        # 9. Confirmar el pedido
        if subscription.state != 'sale':
            subscription.action_confirm()

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Sincronización completada',
                'message': '🟢 Suscripción creada correctamente.',
                'sticky': False,
                'next': {'type': 'ir.actions.client', 'tag': 'reload'},
            }
        }

        # 5. Crear factura
        # invoice_wizard = self.env['sale.advance.payment.inv'].with_context(active_ids=subscription.ids).create({
        #     'advance_payment_method': 'delivered',
        # })
        # invoice_wizard.create_invoices()
        #
        # 6. Obtener la factura generada
        # invoice = subscription.invoice_ids.filtered(lambda inv: inv.state == 'draft')
        # if not invoice:
        #     raise UserError("No se generó factura para este pedido.")
        #
        # 7. Validar factura contra hacienda
        # invoice.action_post()
        #
        # 8. Registrar pago
        # payment_register = self.env['account.payment.register'].with_context(
        #     active_model='account.move',
        #     active_ids=invoice.ids
        # ).create({
        #     'amount': invoice.amount_total,
        #     'payment_date': fields.Date.today(),
        #     'journal_id': self.env['account.journal'].search([('type', '=', 'bank')], limit=1).id,
        #     'payment_method_id': self.env.ref('account.account_payment_method_manual_in').id,
        # })
        # payment_register.action_create_payments()

    @api.onchange('vat')
    def onchange_vat(self):
        if self.vat:
            partner_id = self.env['res.partner'].search([('vat', '=', self.vat)])
            if partner_id:
                partner_id.geo_localize()
                self.partner_id = partner_id
                self.partner_name = partner_id.name
                self.partner_longitude = partner_id.partner_longitude
                self.partner_latitude = partner_id.partner_latitude
                self.country_id = partner_id.country_id
                self.country_code = partner_id.country_code
                self.state_id = partner_id.state_id
                self.city = partner_id.city
                self.email = partner_id.email
                self.phone = partner_id.phone
                self.mobile = partner_id.mobile
                self.street = partner_id.street
                self.street2 = partner_id.street2
                self.zip = partner_id.zip
