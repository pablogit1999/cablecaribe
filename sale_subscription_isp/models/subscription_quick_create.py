# models/subscription_quick_create.py
from dateutil.relativedelta import relativedelta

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

        if not self.product_id:
            raise ValidationError("El campo 'Producto' es obligatorio.")
        if not self.plan_type:
            raise ValidationError("El campo 'Tipo de plan' es obligatorio.")
        if not self.plan_id:
            raise ValidationError("El campo 'Plan' es obligatorio.")
        if not self.payment_term_id:
            raise ValidationError("El campo 'Términos de pago' es obligatorio.")
        if not self.start_date:
            raise ValidationError("El campo 'Fecha de inicio' es obligatorio.")
        if not self.next_invoice_date:
            raise ValidationError("El campo 'Fecha de próxima factura' es obligatorio.")

        if not self.customer_type:
            raise ValidationError("El campo 'Tipo cliente' es obligatorio.")

        if self.quintil_flag and not self.quintil_id:
            raise ValidationError("El campo 'Quintil' es obligatorio cuando la opción 'Quintil' está activada.")

        # 1. Buscar cliente existente por VAT exacto
        partner = self.env['res.partner'].search([('vat', '=', self.vat)], limit=1)

        # 2. Crear cliente si no existe
        if not partner:
            partner = self.env['res.partner'].create({
                'name': self.partner_name,
                'email': self.email,
                'phone': self.phone,
                'street': self.street,
                'street2': self.street2,
                'city': self.city,
                'country_id': self.country_id,
                'country_code': self.country_code,
                'partner_latitude': self.partner_latitude,
                'partner_longitude': self.partner_longitude,
                'state_id': self.state_id,
                'customer_rank': 1
            })

        # 3. Crear suscripción directamente
        plan_isp_id = self.env['cc.isp.plan'].search([('name', '=', self.product_id.name)])
        subscription = self.env['sale.order'].create({
            'partner_id': partner.id,
            'date_order': fields.Date.today(),
            'plan_id': self.plan_id.id,
            'payment_term_id': self.payment_term_id.id,
            'next_invoice_date': self.start_date + relativedelta(months=1),
            'start_date': self.start_date,
            'courtesy': self.courtesy,
            'customer_type': self.customer_type,
            #NUEVAS VARIABLES
            'quintil_flag': self.quintil_flag,
            'quintil_id': self.quintil_id.id,
            'sale_plan_id': plan_isp_id.id,
        })
        subscription.order_line = [(5, 0, 0)]

        if self.plan_type == 'simple':
            plan_amount = plan_isp_id.amount
        elif self.plan_type == 'duo':
            plan_amount = plan_isp_id.amount_duo
        else:
            plan_amount = plan_isp_id.amount

        if self.quintil_flag:
            quintil = self.quintil_id.amount
        else:
            quintil = 0.00
        tax_product = 1 + (self.product_id.taxes_id[0].amount / 100)
        tv_amount = plan_amount * plan_isp_id.tv_percent / 100 / tax_product
        if self.courtesy:
            sop_amount = 0.0
        else:
            sop_amount = plan_amount * plan_isp_id.sop_percent / 100 / tax_product
        internet_amount = ((plan_amount * plan_isp_id.internet_percent / 100) / tax_product) - quintil
        price_unit = tv_amount + sop_amount + internet_amount
        data = {
            'product_id': self.product_id.id,
            'name': self.product_id.name,
            'order_id': subscription.id,
            'product_uom_qty': 1,
            'product_uom': self.product_id.uom_id.id,
            'price_unit': price_unit,
            'display_type': None
        }
        new_line = self.env['sale.order.line'].sudo().create(data)
        subscription.order_line += new_line
        subscription.order_line[0].price_unit = price_unit
        if not self.courtesy:
            product_install_id = self.env['product.product'].search([('default_code', '=', 'SOPORTE')])
            data = {
                'product_id': product_install_id.id,
                'name': product_install_id.name,
                'order_id': subscription.id,
                'product_uom_qty': 1,
                'product_uom': product_install_id.uom_id.id,
                'price_unit': product_install_id.list_price,
                'display_type': None
            }
            new_install_line = self.env['sale.order.line'].sudo().create(data)
            subscription.order_line += new_install_line
        #nueva linea para cruz roja
        tax_red_cross = self.env['product.product'].search([('default_code', '=', '02')])
        data = {
            'product_id': tax_red_cross.id,
            'name': tax_red_cross.name,
            'order_id': subscription.id,
            'product_uom_qty': 1,
            'product_uom': tax_red_cross.uom_id.id,
            'price_unit': tax_red_cross.list_price,
            'display_type': None
        }
        new_red_line = self.env['sale.order.line'].sudo().create(data)
        subscription.order_line += new_red_line
        #nueva linea para 911
        tax_nine_one = self.env['product.product'].search([('default_code', '=', '99')])
        data = {
            'product_id': tax_nine_one.id,
            'name': tax_nine_one.name,
            'order_id': subscription.id,
            'product_uom_qty': 1,
            'product_uom': tax_nine_one.uom_id.id,
            'price_unit': tax_nine_one.list_price,
            'display_type': None
        }
        new_nine_one_line = self.env['sale.order.line'].sudo().create(data)
        subscription.order_line += new_nine_one_line
        # 4. Confirmar el pedido (si aún no lo está)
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
