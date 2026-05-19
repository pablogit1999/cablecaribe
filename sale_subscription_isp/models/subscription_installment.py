# -*- coding: utf-8 -*-
from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import models, fields, api, Command
from odoo.exceptions import UserError
from lxml import etree

from odoo.release import description
from odoo.tools import float_compare, float_round, float_is_zero, format_datetime
from odoo.addons.smartolt_connector.models.connection import ConnectionSmartoltApi




class SubscriptionInstallment(models.Model):
    _name = "subscription.installment"
    _description = "Cuota de suscripción (pendiente/pagada)"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = "is_overdue_fee desc, start asc"

    name = fields.Char(string="No. Cuota", required=True)
    subscription_id = fields.Many2one(
        comodel_name='sale.order', string="Orden de subscripción", ondelete='cascade', required=True)
    subscription_state = fields.Selection(related='subscription_id.subscription_state', string='Estado de la subscripción', store=True)
    contract_number = fields.Char(string="No. Contrato", required=True)
    partner_id = fields.Many2one('res.partner', string="Cliente", required=True)
    start = fields.Date(string="Periodo Desde", required=True, tracking=True)
    end = fields.Date(string="Hasta", required=True, tracking=True)
    due = fields.Date(string="Fecha de vencimiento", required=True, tracking=True)
    month_index = fields.Integer(string="Mes #", help="Mes ordinal desde inicio del contrato")
    amount_internet = fields.Monetary(string="Base Internet", currency_field='currency_id')
    amount_tv = fields.Monetary(string="Base TV", currency_field='currency_id')
    amount_subsidy = fields.Monetary(string="Subsidio estatal", currency_field='currency_id')
    tax_iva = fields.Monetary(string="IVA 13%", currency_field='currency_id')
    tax_911 = fields.Monetary(string="Impuesto 911", currency_field='currency_id')
    tax_red_cross = fields.Monetary(string="Cruz Roja", currency_field='currency_id')
    amount_total = fields.Monetary(string="Total cliente", currency_field='currency_id', tracking=True)
    currency_id = fields.Many2one('res.currency', string="Moneda", required=True,
                                  default=lambda self: self.env.company.currency_id)
    state = fields.Selection([
        ('pending', 'Pendiente'),
        ('paid', 'Pagada'),
        ('mora', 'En Mora'),
        ('upcoming', 'Upcoming'),
        ('cancelled', 'Cancelada')
    ], default='pending', required=True, tracking=True)
    invoice_id = fields.Many2one('account.move', string="Factura", tracking=True)
    payment_ref = fields.Char(string="Referencia de pago (banco)")
    external_reference = fields.Char(string="Referencia externa (opcional)")
    payment_date = fields.Date(string="Fecha de pago", tracking=True)
    amount_sop = fields.Monetary(string="Soporte", currency_field='currency_id')

    # CAMPOS PARA PROMOCIONES Y MORA
    promotion_discount_percent = fields.Float(string="% Descuento Aplicado",
                                              help="Porcentaje de descuento aplicado por promoción")
    promotion_discount_amount = fields.Monetary(string="Descuento Promocional", currency_field='currency_id',
                                                help="Monto del descuento aplicado")
    amount_before_promotion = fields.Monetary(string="Monto Original", currency_field='currency_id',
                                              help="Monto antes de aplicar promoción")
    is_installation_fee = fields.Boolean(string="Es cuota de instalación", compute="_compute_is_installation_fee",
                                         store=True)
    promotion_applied = fields.Boolean(string="Promoción Aplicada", default=False)
    is_overdue_fee = fields.Boolean(string="Es cuota de mora", compute="_compute_is_overdue_fee", store=True)
    original_installment_id = fields.Many2one('subscription.installment', string="Cuota Original",
                                              help="Cuota original que generó esta mora")

    # CAMPO PARA CONTROLAR CREACIÓN DE SERVICIOS
    service_task_created = fields.Boolean(string="Servicio Creado", default=False,
                                          help="Indica si ya se creó la tarea de servicio para esta instalación")

    fee_details = fields.Text(string="Detalle Cuota")

    # _sql_constraints = [
    #     ('unique_subscription_due', 'unique(subscription_id, due)',
    #      'Ya existe una cuota para ese contrato y fecha.')
    # ]
    installment_observation = fields.Char(string="Observación", compute="_compute_installment_observation",
                                          store=True, help="Descripción automática del tipo de cuota")
    custom_installment_observation = fields.Char(string='Observación Personalizada')
    balance = fields.Float('Saldo', compute='compute_balance_advance', store=True, help="Saldo de la cuota")
    advance = fields.Float('Abono', compute='compute_balance_advance', store=True,)
    invoice_payment_state = fields.Selection(
        related='invoice_id.payment_state',
        store=True,
        string="Estado de pago"
    )
    payment_ids = fields.One2many('subscription.installment.payment', 'subscription_installment_id', string="Pagos")
    payment_value = fields.Monetary('Pago')
    product_id = fields.Many2one('product.template', string="Producto", domain=[('additional_service', '=', True)],)
    product_price = fields.Monetary('Precio')
    product_qty = fields.Integer('Cantidad', default=1)
    additional_service_description = fields.Text('Descripción del Servicio')

    street = fields.Char(string='Calle', related='subscription_id.location_id.street', readonly=True)
    street2 = fields.Char(string='Calle 2', related='subscription_id.location_id.street2', readonly=True)
    zip = fields.Char(string='Código postal', change_default=True, related='subscription_id.location_id.zip', readonly=True)
    city = fields.Char(string='Ciudad', related='subscription_id.location_id.city', readonly=True)
    state_id = fields.Many2one("res.country.state", string='Provincia', ondelete='restrict',
                               domain="[('country_id', '=?', country_id)]", related='subscription_id.location_id.state_id',
                               readonly=True)
    country_id = fields.Many2one('res.country', string='País', ondelete='restrict', related='subscription_id.location_id.country_id',
                                 readonly=True)
    country_code = fields.Char(related='country_id.code', string="Código País")
    county_id = fields.Many2one("res.country.county", string="Canton", related='subscription_id.location_id.county_id', readonly=True)
    district_id = fields.Many2one("res.country.district", string="Distrito", related='subscription_id.location_id.district_id',
                                  readonly=True)
    neighborhood_id = fields.Many2one("res.country.neighborhood", string="Barrio",
                                      related='subscription_id.location_id.neighborhood_id', readonly=True)
    partner_latitude = fields.Float(string='Latitud', digits=(10, 7),
                                    related='subscription_id.location_id.partner_latitude', readonly=True)
    partner_longitude = fields.Float(string='Longitud', digits=(10, 7),
                                     related='subscription_id.location_id.partner_longitude', readonly=True)

    new_street = fields.Char(string='Calle', readonly=False)
    new_street2 = fields.Char(string='Calle 2', readonly=False)
    new_zip = fields.Char(string='Código postal', change_default=True,
                      readonly=False)
    new_city = fields.Char(string='Ciudad', readonly=False)
    new_state_id = fields.Many2one("res.country.state", string='Provincia', ondelete='restrict',
                               domain="[('country_id', '=?', country_id)]",
                               readonly=False)
    new_country_id = fields.Many2one('res.country', string='País', ondelete='restrict',
                                 readonly=False)
    new_country_code = fields.Char(related='new_country_id.code', string="Código País")
    new_county_id = fields.Many2one("res.country.county", string="Canton",
                                readonly=False)
    new_district_id = fields.Many2one("res.country.district", string="Distrito",
                                  readonly=False)
    new_neighborhood_id = fields.Many2one("res.country.neighborhood", string="Barrio", readonly=False)
    new_partner_latitude = fields.Float(string='Latitud', digits=(10, 7), readonly=False)
    new_partner_longitude = fields.Float(string='Longitud', digits=(10, 7), readonly=False)

    adjust_amount = fields.Float(string='Tarija', digits=(10, 7), readonly=False, tracking=True)

    # usados para reversar estados de quintil
    paid_with_quintil = fields.Boolean(string='Cuota pagada con quintil', readonly=True)
    last_quintil_id = fields.Many2one('cable.caribe.quintil')
    last_plan_id = fields.Many2one('smartolt.plan')

    def _is_product_exonerated_for_partner(self, partner, product):
        return bool(
            partner
            and hasattr(partner, '_is_cabys_exoneration_allowed')
            and partner._is_cabys_exoneration_allowed(product=product)
        )

    def _get_effective_product_iva_rate(self, partner, product, default_rate):
        if partner and hasattr(partner, '_get_effective_sale_iva_rate'):
            return partner._get_effective_sale_iva_rate(product, default_rate)
        return default_rate or 0.0

    def _get_invoice_tax_ids_for_product(self, partner, product):
        if not product:
            return []

        if self._is_product_exonerated_for_partner(partner, product):
            sale_iva_exonerated = self.env['account.tax'].search(
                [('iva_tax_code', '=', '08'), ('name', '=', 'IVA EXONERADO'), ('type_tax_use', '=', 'sale')],
                limit=1
            )
            if not sale_iva_exonerated:
                raise UserError("No se encontro el impuesto de IVA EXONERADO")
            return sale_iva_exonerated.ids

        return product.taxes_id.ids

    @api.onchange('product_id' ,'product_qty')
    def _onchange_product_id(self):
        for rec in self:
            rec.name = "400000"
            rec.installment_observation = rec.product_id.name
            rec.partner_id = rec.subscription_id.partner_id
            rec.contract_number = rec.subscription_id.contract_number
            rec._compute_additional_service_amounts()
            if rec.product_id.default_code == 'CAMBIO':
                rec.new_street = rec.street
                rec.new_street2 = rec.street2
                rec.new_zip = rec.zip
                rec.new_city = rec.city
                rec.new_state_id = rec.state_id
                rec.new_country_id = rec.country_id
                rec.new_county_id = rec.county_id
                rec.new_district_id = rec.district_id
                rec.new_neighborhood_id = rec.neighborhood_id
                rec.new_partner_latitude = rec.partner_latitude
                rec.new_partner_longitude = rec.partner_longitude

    def _compute_additional_service_amounts(self):
        for rec in self:
            product = rec.product_id
            if not product:
                rec.product_price = 0.0
                rec.amount_sop = 0.0
                rec.tax_iva = 0.0
                rec.tax_911 = 0.0
                rec.tax_red_cross = 0.0
                rec.amount_total = 0.0
                continue

            base_amount = (product.list_price or 0.0) * (rec.product_qty or 0.0)
            iva_rate = product.taxes_id[:1].amount if product.taxes_id else 0.0
            iva_rate = rec._get_effective_product_iva_rate(rec.partner_id, product, iva_rate)
            rec.product_price = product.list_price
            rec.amount_sop = base_amount
            rec.tax_iva = base_amount * (iva_rate / 100.0)

            tax_911_product = self.env['product.product'].search([('default_code', '=', '99')], limit=1)
            tax_red_cross_product = self.env['product.product'].search([('default_code', '=', '02')], limit=1)
            tax_911_rate = (tax_911_product.lst_price or 0.0) / 100.0
            tax_red_cross_rate = (tax_red_cross_product.lst_price or 0.0) / 100.0

            rec.tax_911 = base_amount * tax_911_rate if product.include_911_tax else 0.0
            rec.tax_red_cross = base_amount * tax_red_cross_rate if product.include_red_cross_tax else 0.0
            rec.amount_total = base_amount + rec.tax_iva + rec.tax_911 + rec.tax_red_cross


    @api.onchange('start')
    def _onchange_start(self):
        if self.name and self.name.startswith('4'):
            self.end = self.start
            self.due = self.start

    @api.depends('name', 'is_installation_fee', 'is_overdue_fee' , 'custom_installment_observation')
    def _compute_installment_observation(self):
        """Calcular observación automática según el tipo de cuota"""
        for record in self:
            if record.is_installation_fee:
                record.installment_observation = "CUOTA DE INSTALACIÓN"
            elif record.is_overdue_fee:
                record.installment_observation = "CUOTA DE MORA"
            elif record.name and record.name.startswith('2'):  # Cuotas de servicio (200001, 200002, etc.)
                record.installment_observation = "CUOTA MENSUAL"
            elif record.product_id and record.product_id.additional_service:
                record.installment_observation = record.product_id.name
            else:
                record.installment_observation = "CUOTA GENERAL"
            if record.custom_installment_observation:
                record.installment_observation = record.custom_installment_observation

    @api.depends('name')
    def _compute_is_installation_fee(self):
        """Identificar si es cuota de instalación"""
        for record in self:
            record.is_installation_fee = record.name == '100000'

    @api.depends('name')
    def _compute_is_overdue_fee(self):
        """Identificar si es cuota de mora"""
        for record in self:
            record.is_overdue_fee = record.name and record.name.startswith('3000')

    @api.depends('amount_total', 'payment_ids', 'payment_ids.type', 'payment_ids.amount')
    def compute_balance_advance(self):
        for rec in self:
            amount = sum([payment.amount for payment in rec.payment_ids if payment.type == 'payment'])
            credit_notes =  sum([payment.amount for payment in rec.payment_ids if payment.type == 'credit_note'])
            rec.balance = rec.amount_total - amount + credit_notes
            rec.advance = amount - credit_notes

    def mark_as_paid(self):
        """Marcar cuota como pagada, linkear factura y referencia"""
        for rec in self:
            rec.state = 'paid'
            rec.subscription_id.compute_location()
            rec.payment_date = fields.Date.context_today(self)
            rec.quintil_tax_verificate()
            if rec.name == '100000' and not rec.service_task_created:
                rec._create_installation_service()
            if rec.name and rec.name.startswith('4'):
                rec._create_additional_service()
            remaining_overdue = self.get_pending_overdue_fees(rec.subscription_id.id)
            reactive = self.subscription_id._can_reactivate_service()
            if reactive and rec.subscription_id.subscription_state == '8_cut':
                # No hay más moras pendientes, reactivar servicio
                rec.subscription_id.action_set_subscription_state_progress()

    def activate_dummy(self):
        """Marcar cuota como pagada, linkear factura y referencia"""
        for rec in self:
            reactive = self.subscription_id._can_reactivate_service()
            if reactive and rec.subscription_id.subscription_state == '8_cut':
                # No hay más moras pendientes, reactivar servicio
                rec.subscription_id.action_set_subscription_state_progress()

    def mark_as_pending(self):
        """Marcar cuota como pendiente, linkear factura y referencia"""
        for rec in self:
            rec.state = 'pending'
            rec.payment_date = False
            rec.quintil_tax_verificate()
            reactive = self.subscription_id._can_reactivate_service()
            if reactive and rec.subscription_id.subscription_state == '8_cut':
                # No hay más moras pendientes, reactivar servicio
                rec.subscription_id.action_set_subscription_state_progress()
            if not reactive:
                rec.subscription_id.action_set_subscription_state_cut()

    def mark_as_cancelled(self):
        """Marcar cuota como cancelada, linkear factura y referencia"""
        for rec in self:
            rec.state = 'cancelled'
            rec.payment_date = False
            rec.quintil_tax_verificate()
            reactive = self.subscription_id._can_reactivate_service()
            if reactive and rec.subscription_id.subscription_state == '8_cut':
                # No hay más moras pendientes, reactivar servicio
                rec.subscription_id.action_set_subscription_state_progress()
            if not reactive:
                rec.subscription_id.action_set_subscription_state_cut()

    def mark_as_upcoming(self):
        """Marcar cuota como upcoming, linkear factura y referencia"""
        for rec in self:
            rec.state = 'upcoming'
            rec.payment_date = False
            rec.quintil_tax_verificate()
            reactive = self.subscription_id._can_reactivate_service()
            if reactive and rec.subscription_id.subscription_state == '8_cut':
                # No hay más moras pendientes, reactivar servicio
                rec.subscription_id.action_set_subscription_state_progress()
            if not reactive:
                rec.subscription_id.action_set_subscription_state_cut()


    @api.constrains('invoice_payment_state')
    def set_quote_state(self):
        for rec in self:
            if rec.invoice_payment_state == 'paid' or float_is_zero(rec.amount_total,0):
                rec.mark_as_paid()
            else:
                if rec.subscription_id.subscription_state in ['3_progress','9_to_install']:
                    reactive = rec.subscription_id._can_reactivate_service()
                    if not reactive:
                        rec.subscription_id.action_set_subscription_state_cut()
                if rec.invoice_payment_state == 'reversed':
                    rec.quintil_tax_verificate()
                if rec.start > fields.Date.context_today(self):
                    rec.state = 'upcoming'
                else:
                    rec.state = 'pending'

    # no se puede poner amount_total en set_quote_state porque crea un bucle
    @api.constrains('invoice_payment_state', 'amount_total')
    def set_quote_state_dummy(self):
        for rec in self:
            if rec.invoice_payment_state == 'paid' or float_is_zero(rec.amount_total, 0):
                rec.state = 'paid'
                    # rec.mark_as_paid()

    # def write(self, vals):
    #     res = super().write(vals)
    #
    #     tracked = {'invoice_payment_state', 'amount_total', 'start'}
    #     if tracked.intersection(vals.keys()):
    #         today = fields.Date.context_today(self)
    #         for rec in self:
    #             # 1) Si está pagada o total 0 → marcar pagada
    #             if rec.invoice_payment_state == 'paid' or float_is_zero(
    #                     rec.amount_total, precision_rounding=rec.currency_id.rounding
    #             ):
    #                 rec.mark_as_paid()
    #
    #             # 2) Si el contrato está en estados X y no puede reactivarse → cortar
    #             if rec.subscription_id and rec.subscription_id.subscription_state in ['3_progress', '9_to_install']:
    #                 if not rec.subscription_id._can_reactivate_service():
    #                     rec.subscription_id.action_set_subscription_state_cut()
    #
    #             # 3) Si reversada → verificación
    #             if rec.invoice_payment_state == 'reversed':
    #                 rec.quintil_tax_verificate()
    #
    #             # 4) State upcoming/pending
    #             if rec.start and rec.start > today:
    #                 rec.state = 'upcoming'
    #             else:
    #                 # evita pisar si ya quedó pagada por mark_as_paid()
    #                 if rec.invoice_payment_state != 'paid' and not float_is_zero(
    #                         rec.amount_total, precision_rounding=rec.currency_id.rounding
    #                 ):
    #                     rec.state = 'pending'
    #
    #     return res



    def quintil_tax_verificate(self):
        for rec in self:
            # old_state = rec.state
            if (rec.subscription_id.quintil_flag and
                    not rec.is_installation_fee and
                    not rec.is_overdue_fee and rec.name.startswith('2') and rec.invoice_payment_state == 'paid'):
                rec.last_quintil_id = rec.subscription_id.quintil_id.id
                rec.last_plan_id = rec.subscription_id.sale_plan_id.id
                rec.paid_with_quintil = True
                rec.subscription_id.update_subsidy_months_count()
                if rec.subscription_id.partner_id.total_subsidy_months >= 36:
                    rec.subscription_id.quintil_flag = False
                    rec.subscription_id.quintil_id = False
                    rec.subscription_id.action_change_plan()
                # volver a poner quintil y flag y plan anterior
            if rec.invoice_payment_state == 'reversed' and rec.last_quintil_id:
                rec.subscription_id.quintil_flag = True
                rec.subscription_id.quintil_id = rec.last_quintil_id.id
                rec.subscription_id.sale_plan_id = rec.last_plan_id.id
                rec.paid_with_quintil = False
                rec.subscription_id.update_subsidy_months_count()
                if rec.subscription_id.partner_id.total_subsidy_months < 36:
                    rec.subscription_id.quintil_flag = True
                    rec.subscription_id.quintil_id = rec.last_quintil_id.id or rec.subscription_id.quintil_id.id
                    rec.subscription_id.sale_plan_id = rec.last_plan_id.id or rec.subscription_id.sale_plan_id.id



    def _create_installation_service(self):
        """Crear tarea de servicio cuando se paga la instalación"""
        for record in self:
            if record.name != '100000':
                continue
            if record.service_task_created:
                continue
            # Buscar proyecto de servicios externos
            project = self.env['project.project'].search([('name', 'ilike', 'Servicio externo')], limit=1)
            if not project:
                # Crear proyecto si no existe
                project = self.env['project.project'].create({
                    'name': 'Servicio externo',
                    'partner_id': False,
                })
            # Crear tarea de instalación
            service_task = self.env['project.task'].create({
                'name': f'Instalación de servicio - {record.contract_number}',
                'partner_id': record.partner_id.id,
                'description': f'Instalación de servicio para contrato {record.contract_number}\n'
                               f'Cliente: {record.partner_id.name}\n'
                               f'Cuota de instalación pagada: {record.amount_total}\n'
                               f'Fecha de pago: {record.payment_date}',
                'project_id': project.id,
                'user_ids': [(5, 0, 0)],
                'it_is_an_installation': True,
                'service_type': 'install',
                # 'planned_date_begin': fields.Date.today(),
                # 'date_deadline': fields.Date.today(),
                'sale_order_id': record.subscription_id.id,
                'contract_id': record.subscription_id.id,
                'subs_street': self.subscription_id.street,
                'subs_street2': self.subscription_id.street2,
                'subs_city': self.subscription_id.city,
                'subs_zip': self.subscription_id.zip,
                'subs_country_id': self.subscription_id.country_id.id,
                'subs_state_id': self.subscription_id.state_id.id,
                'subs_county_id': self.subscription_id.county_id.id,
                'subs_neighborhood_id': self.subscription_id.neighborhood_id.id,
                'subs_district_id': self.subscription_id.district_id.id,
                'subs_partner_latitude': self.subscription_id.partner_latitude,
                'subs_partner_longitude': self.subscription_id.partner_longitude,
            })
            record.service_task_created = True
            return service_task
        return None

    def _create_additional_service(self):
        """Crear tarea de servicio cuando se paga la instalación"""
        for record in self:
            # Buscar proyecto de servicios externos
            project = self.env['project.project'].search([('name', 'ilike', 'Servicio externo')], limit=1)
            if not project:
                # Crear proyecto si no existe
                project = self.env['project.project'].create({
                    'name': 'Servicio externo',
                    'partner_id': False,
                })
            if self.product_id.default_code == 'CAMBIO':
                service_type = 'transfer'
                additional_service_description = self.additional_service_description
            elif self.product_id.default_code == 'MANO':
                service_type = 'tv_additional'
                additional_service_description = self.additional_service_description
            else:
                continue
            # Crear tarea de instalación
            service_task = self.env['project.task'].create({
                'name': f'{record.installment_observation} - {record.contract_number}',
                'partner_id': record.partner_id.id,
                'contract_id': record.subscription_id.id,
                'description': additional_service_description,
                'project_id': project.id,
                'service_type': service_type,
                'planned_date_begin': fields.Date.today(),
                'date_deadline': fields.Date.today(),
                'sale_order_id': record.subscription_id.id,
                'subs_street': self.subscription_id.street,
                'subs_street2': self.subscription_id.street2,
                'subs_city': self.subscription_id.city,
                'subs_zip': self.subscription_id.zip,
                'subs_country_id': self.subscription_id.country_id.id,
                'subs_state_id': self.subscription_id.state_id.id,
                'subs_county_id': self.subscription_id.county_id.id,
                'subs_neighborhood_id': self.subscription_id.neighborhood_id.id,
                'subs_district_id': self.subscription_id.district_id.id,
                'subs_partner_latitude': self.subscription_id.partner_latitude,
                'subs_partner_longitude': self.subscription_id.partner_longitude,
            })
            record.service_task_created = True
            if service_task.service_type == 'transfer':
                service_task.set_location_info_from_invoice()
                service_task.new_street = self.new_street
                service_task.new_street2 = self.new_street2
                service_task.new_zip = self.new_zip
                service_task.new_city = self.new_city
                service_task.new_state_id = self.new_state_id
                service_task.new_country_id = self.new_country_id
                service_task.new_county_id = self.new_county_id
                service_task.new_district_id = self.new_district_id
                service_task.new_neighborhood_id = self.new_neighborhood_id
                service_task.new_partner_latitude = self.new_partner_latitude
            return service_task
        return None

    @api.model
    def create(self, vals):
        """Sobrescribir create para crear servicios de instalación"""
        installment = super().create(vals)
        if installment.name and installment.name.startswith(('4', '5')) and installment.product_id:
            installment._compute_additional_service_amounts()
        # Crear servicio si es instalación
        if (installment.name == '100000' and
                not installment.service_task_created and installment.state == 'paid'):
            installment._create_installation_service()
        return installment

    def name_get(self):
        """Personalizar nombre mostrado"""
        result = []
        for record in self:
            if record.is_installation_fee:
                display_name = f"Instalación - {record.contract_number}"
            elif record.product_id and record.product_id.additional_service:
                display_name = f"{record.product_id.name} - {record.contract_number} ({record.start.strftime('%b %Y')})"
            elif record.promotion_applied:
                display_name = f"Cuota {record.month_index - 1:02d} - {record.contract_number} ({record.start.strftime('%b %Y')}) - Promoción {record.promotion_discount_percent}%"
            else:
                display_name = f"Cuota {record.month_index - 1:02d} - {record.contract_number} ({record.start.strftime('%b %Y')})"
            result.append((record.id, display_name))
        return result

    def process_overdue_installments(self):
        """Busca cuotas vencidas y encola un job por cuota."""
        today = fields.Date.context_today(self)
        cutoff_day = int(self.env['ir.config_parameter'].sudo().get_param('fecha_vencimiento', '11'))

        if cutoff_day < 0:
            cutoff_day = 0

        cutoff_date = today + relativedelta(days=-cutoff_day)
        overdue_installments = self.search([
            ('state', '=', 'pending'),
            ('start', '<=', cutoff_date),
            ('is_installation_fee', '=', False),
            ('is_overdue_fee', '=', False),
            ('name', 'like', '2%'),
        ])

        base_eta = fields.Datetime.now()
        enqueued_count = 0

        for index, installment in enumerate(overdue_installments):
            eta = base_eta + timedelta(seconds=index)
            installment.with_delay(
                eta=eta,
                priority=20,
                description=f"Procesar mora cuota {installment.id}",
                identity_key=f"subscription_installment_overdue_{installment.id}",
            )._process_single_overdue_installment_job(cutoff_date)
            enqueued_count += 1

        return enqueued_count

    def _process_single_overdue_installment_job(self, cutoff_date=False):
        """Procesa una sola cuota vencida dentro del job."""
        self.ensure_one()

        if self.state != 'pending' or self.is_installation_fee or self.is_overdue_fee or not self.name:
            return False

        if not self.name.startswith('2'):
            return False

        if cutoff_date and self.start > cutoff_date:
            return False

        existing_mora = self.search([
            ('original_installment_id', '=', self.id),
            ('is_overdue_fee', '=', True)
        ], limit=1)
        if existing_mora:
            return False

        self._create_overdue_fee(self)
        self.state = 'mora'
        return True

    def action_credit_note(self):
        for record in self:
            if record.invoice_id:
                invoice = record.invoice_id

                for aml in record.invoice_id._get_reconciled_amls():
                    if aml.move_id.payment_id:
                        aml.move_id.payment_id.action_draft()
                        aml.move_id.payment_id.action_cancel()
                    else:
                        aml.move_id.button_draft()
                        aml.move_id.button_cancel()
                # Make a credit note

                reference_document_id = self.env.ref('cr_electronic_invoice.ReferenceDocument_4')
                if record.invoice_id.tipo_documento == 'FE':
                    reference_document_id = self.env.ref(
                        'cr_electronic_invoice.ReferenceDocument_1')
                reference_code_id = self.env.ref('cr_electronic_invoice.ReferenceCode_1')
                credit_note_wizard = self.env['account.move.reversal'].with_context(
                    {'active_ids': [record.invoice_id.id], 'active_id': record.invoice_id.id,
                     'active_model': 'account.move'}).create({
                    'reason': '"Anulación de factura"',
                    'journal_id': record.invoice_id.journal_id.id,
                    'reference_document_id': reference_document_id.id,
                    'reference_code_id': reference_code_id.id,
                })
                credit_note_wizard._compute_from_moves()
                default_vals = {
                    **credit_note_wizard._prepare_default_reversal(invoice),
                    # aquí puedes inyectar campos extra
                }
                new_moves = invoice._reverse_moves(
                    default_values_list=[default_vals],
                    cancel=True,  # 👈 esto hace la conciliación factura <-> NC
                )
                new_moves.button_draft()
                new_moves.action_post()
                return new_moves



    def _create_overdue_fee(self, original_installment):
        """Crear cuota de mora para una cuota vencida"""
        # Obtener producto de mora
        mora_product = self.env['product.product'].search([('default_code', '=', 'MORA')], limit=1)
        if not mora_product:
            raise UserError("No se encontró el producto MORA. Debe configurarlo primero.")

        tax_rate_mora = mora_product.taxes_id[:1].amount if mora_product.taxes_id else 13.0
        tax_rate_mora = self._get_effective_product_iva_rate(
            original_installment.partner_id, mora_product, tax_rate_mora
        )
        mora_amount = mora_product.list_price if mora_product else 0.0
        pasub_price_tax = mora_amount * (tax_rate_mora / 100.0)
        pasub_price_total = mora_amount + pasub_price_tax

        # Generar código de cuota de mora: 3000 + número de cuota original
        original_number = original_installment.name.replace('200', '').replace('100', '')
        if original_installment.is_installation_fee:
            mora_code = f"300000"  # Mora de instalación
        else:
            mora_code = f"3000{original_number}"

        # Crear cuota de mora
        mora_installment = self.create({
            'name': mora_code,
            'subscription_id': original_installment.subscription_id.id,
            'contract_number': original_installment.contract_number,
            'partner_id': original_installment.partner_id.id,
            'start': original_installment.due + relativedelta(days=1),  # Inicia desde la fecha de vencimiento original
            'end': fields.Date.today(),
            'due': fields.Date.today() + relativedelta(days=30),  # 30 días para pagar la mora
            'month_index': original_installment.month_index,
            'currency_id': original_installment.currency_id.id,
            'amount_internet': 0.0,
            'amount_tv': 0.0,
            'amount_subsidy': 0.0,
            'amount_sop': mora_amount,  # La mora va en soporte
            'tax_iva': pasub_price_tax if pasub_price_tax else 0.0,
            'tax_911': 0.0,
            'tax_red_cross': 0.0,
            'amount_total': pasub_price_total,
            'original_installment_id': original_installment.id,
            'state': 'mora'
        })

        return mora_installment

    @api.model
    def has_pending_overdue_fees(self, subscription_id):
        """Verificar si una suscripción tiene cuotas de mora pendientes"""
        return bool(self.search([
            ('subscription_id', '=', subscription_id),
            ('is_overdue_fee', '=', True),
            ('state', '=', 'pending')
        ], limit=1))

    @api.model
    def get_pending_overdue_fees(self, subscription_id):
        """Obtener cuotas de mora pendientes de una suscripción"""
        return self.search([
            ('subscription_id', '=', subscription_id),
            ('is_overdue_fee', '=', True),
            ('state', 'in', ['mora'])
        ])

    # MÉTODO PARA PREVIEW DE FACTURAS
    def get_invoice_preview(self):
        self.ensure_one()
        if self.invoice_id:
            return {
                'type': 'ir.actions.act_window',
                'res_model': 'account.move',
                'view_mode': 'form',
                'res_id': self.invoice_id.id,
                'target': 'current',
            }
        return False

    def _create_invoice_from_installments(self, installments, payment_method_id=False, total_cashbox_payment=0.0, change=0):
        if not installments:
            return False
        if not payment_method_id:
            payment_method_id = self.env.ref("cr_electronic_invoice.PaymentMethods_1").id
        partner = installments[0].subscription_id.partner_id
        today = fields.Date.context_today(self.with_context(tz='America/Costa_Rica'))
        invoice_vals = {
            'partner_id': partner.id, 'move_type': 'out_invoice',
            'invoice_date': today, 'invoice_line_ids': [],
            'payment_methods_id': payment_method_id,
            'contract_id': installments[0].subscription_id.id,
            'advance': installments[0].subscription_id.advance_balance,
            'amount_cashbox_payment': total_cashbox_payment,
            'change': change
        }

        # Agrupar por tipo de componente
        # total_911 = sum(installments.mapped('tax_911'))
        # total_red_cross = sum(installments.mapped('tax_red_cross'))

        # Agrupar por tipo de componente
        total_911 = 0
        total_red_cross = 0

        # Obtener cuentas contables
        income_account = self._get_income_account()
        tax_account = self._get_tax_account()

        # Buscar productos

        internet_product = self.env['product.product'].search(
            [('name', 'ilike', installments.subscription_id.sale_plan_id.name)], limit=1)
        tv_product = self.env['product.product'].search([('default_code', '=', 'TV')], limit=1)
        sop_product = self.env['product.product'].search([('default_code', '=', 'SOPORTE')], limit=1)
        pasub_product = self.env['product.product'].search([('default_code', '=', 'PASUB')], limit=1)
        mora_product = self.env['product.product'].search([('default_code', '=', 'MORA')], limit=1)
        tax_911_product = self.env['product.product'].search([('default_code', '=', '99')], limit=1)
        tax_red_cross_product = self.env['product.product'].search([('default_code', '=', '02')], limit=1)

        code_discount = self.env['discount.code'].search([('code', '=', '07')])

        for installment in installments:
            # Determinar tipo de cuota y facturar apropiadamente
            if installment.is_overdue_fee:
                # Cuota de mora - usar producto MORA
                invoice_vals['invoice_line_ids'].append((0, 0, {
                    'name': f'{mora_product.name} - Contrato: {installment.subscription_id.contract_number}',
                    'product_id': mora_product.id if mora_product else False,
                    'quantity': 1,
                    'price_unit': installment.amount_sop,
                    'account_id': mora_product.property_account_income_id.id or mora_product.categ_id.property_account_income_categ_id.id or income_account.id,
                    'tax_ids': [(6, 0, self._get_invoice_tax_ids_for_product(partner, mora_product))],
                }))
            elif installment.is_installation_fee:
                # Cuota de instalación - usar producto PASUB
                invoice_vals['invoice_line_ids'].append((0, 0, {
                    'name': f'{pasub_product.name} - Contrato: {installment.subscription_id.contract_number}',
                    'product_id': pasub_product.id if pasub_product else False,
                    'quantity': 1,
                    'price_unit': installment.amount_sop,
                    'account_id': pasub_product.property_account_income_id.id or pasub_product.categ_id.property_account_income_categ_id.id or income_account.id,
                    'tax_ids': [(6, 0, self._get_invoice_tax_ids_for_product(partner, pasub_product))],
                }))
            elif installment.product_id.additional_service:
                unit_price = installment.product_price or installment.product_id.list_price
                if installment.product_qty:
                    unit_price = (installment.amount_sop or 0.0) / installment.product_qty
                additional_product = installment.product_id.product_variant_id
                invoice_vals['invoice_line_ids'].append((0, 0, {
                    'name': f'{installment.product_id.name} - Contrato: {installment.subscription_id.contract_number}',
                    'product_id': additional_product.id if additional_product else False,
                    'quantity': installment.product_qty,
                    'price_unit': unit_price,
                    'account_id': installment.product_id.property_account_income_id.id or installment.product_id.categ_id.property_account_income_categ_id.id or income_account.id,
                    'tax_ids': [(6, 0, self._get_invoice_tax_ids_for_product(partner, additional_product))],
                }))
                total_911 += installment.tax_911
                total_red_cross += installment.tax_red_cross
            else:
                # Cuotas de servicio normal - descomponer en componentes
                if installment.amount_internet > 0:
                    invoice_vals['invoice_line_ids'].append((0, 0, {
                        'name': f'{internet_product.name} - Período: {installment.start.strftime("%m/%Y")} - Contrato: {installment.subscription_id.contract_number}',
                        'product_id': internet_product.id,
                        'quantity': 1,
                        'price_unit': installment.amount_internet,
                        'account_id': internet_product.property_account_income_id.id or internet_product.categ_id.property_account_income_categ_id.id or income_account.id,
                        'tax_ids': [(6, 0, self._get_invoice_tax_ids_for_product(partner, internet_product))],
                        # 'discount': installment.promotion_discount_percent,
                        # 'discount_code_id': code_discount.id,
                    }))
                    total_911 += installment.amount_internet * (tax_911_product.lst_price/100)
                    total_red_cross += installment.amount_internet * (tax_red_cross_product.lst_price/100)

                if installment.amount_tv > 0:
                    invoice_vals['invoice_line_ids'].append((0, 0, {
                        'name': f'{internet_product.name} - Período: {installment.start.strftime("%m/%Y")} - Contrato: {installment.subscription_id.contract_number}',
                        'product_id': tv_product.id,
                        'quantity': 1,
                        'price_unit': installment.amount_tv,
                        'account_id': tv_product.property_account_income_id.id or tv_product.categ_id.property_account_income_categ_id.id or income_account.id,
                        'tax_ids': [(6, 0, self._get_invoice_tax_ids_for_product(partner, tv_product))],
                        # 'discount': installment.promotion_discount_percent,
                        # 'discount_code_id': code_discount.id,
                    }))

                if installment.amount_sop > 0:
                    invoice_vals['invoice_line_ids'].append((0, 0, {
                        'name': f'{sop_product.name} - Período: {installment.start.strftime("%m/%Y")} - Contrato: {installment.subscription_id.contract_number}',
                        'product_id': sop_product.id if sop_product else False,
                        'quantity': 1,
                        'price_unit': installment.amount_sop,
                        'account_id': sop_product.property_account_income_id.id or sop_product.categ_id.property_account_income_categ_id.id or income_account.id,
                        'tax_ids': [(6, 0, self._get_invoice_tax_ids_for_product(partner, sop_product))],
                        # 'discount': installment.promotion_discount_percent,
                        # 'discount_code_id': code_discount.id,
                    }))

        if total_911 > 0:
            invoice_vals['invoice_line_ids'].append((0, 0, {
                'name': f'{tax_911_product.name}',
                'product_id': tax_911_product.id if tax_911_product else False,
                'quantity': 1,
                'price_unit': total_911,
                'account_id': tax_911_product.property_account_income_id.id or tax_account.id,
            }))

        if total_red_cross > 0:
            invoice_vals['invoice_line_ids'].append((0, 0, {
                'name': f'{tax_red_cross_product.name}',
                'product_id': tax_red_cross_product.id if tax_red_cross_product else False,
                'quantity': 1,
                'price_unit': total_red_cross,
                'account_id': tax_red_cross_product.property_account_income_id.id or tax_account.id,
            }))

        invoice = self.env['account.move'].create(invoice_vals)
        self._ensure_payment_terms(invoice)
        invoice.action_post()
        for installment in installments:
            installment.write({'invoice_id': invoice.id})
        return invoice

    def _create_subscription_payment_detail(self, installments ,invoice_id, payment_id):
        for installment in installments:
            if installments._name == 'subscription.installment':
                subscription_installment_id =  installment
            else:
                subscription_installment_id =  installment.installment_id
            if invoice_id:
                invoice_ref = invoice_id.id
            else:
                invoice_ref = False
            self.payment_ids.create({'name': payment_id.ref,
                                    'date': fields.Date.today(),
                                    'type': 'payment',
                                    'subscription_installment_id': subscription_installment_id.id,
                                    'invoice_id': invoice_ref,
                                    'payment_id': payment_id.id,
                                    'amount': installment.amount_total})

    def _create_payment_from_invoice(self, invoice, amount, journal_code):
        journal_id = self.env['account.journal'].search([('code', '=', journal_code)], limit=1)
        if not journal_id:
            raise UserError("No se encontró método de pago configurado para el código {}".format(journal_code))
        partner = invoice.partner_id
        contract_ref = invoice.contract_id.contract_number
        payment_lines_to_reconcile = self.env['account.move.line']
        prev_payments = self.env['account.payment'].search([
            ('partner_id', '=', partner.id),
            ('state', '=', 'posted'),
            ('contract_id', '=', invoice.contract_id.id),
        ])

        # se usa para buscar abonos previos
        for pay in prev_payments:
            credit_lines = pay.line_ids.filtered(
                lambda l: l.account_id.account_type == 'asset_receivable'
                          and not l.reconciled
            )
            payment_lines_to_reconcile += credit_lines
        payment = None
        if amount > 0:
            payment_method_line = journal_id.inbound_payment_method_line_ids[:1]
            if not payment_method_line:
                raise UserError("No se ha configurado un método de pago de entrada para el diario de caja.")

            payment = self.env['account.payment'].create({
                'payment_type': 'inbound',
                'partner_type': 'customer',
                'partner_id': partner.id,
                'amount': amount,
                'currency_id': invoice.currency_id.id,
                'journal_id': journal_id.id,
                'payment_method_line_id': payment_method_line.id,
                'contract': contract_ref,
                'ref': f'Pago cuotas contrato {contract_ref}',
                'contract_id': invoice.contract_id.id,
            })
            payment.action_post()
            new_lines = payment.line_ids.filtered(
                lambda l: l.account_id.account_type == 'asset_receivable' and not l.reconciled
            )
            payment_lines_to_reconcile += new_lines
        inv_lines = invoice.line_ids.filtered(
            lambda r: r.account_id.account_type == 'asset_receivable' and not r.reconciled
        )
        all_lines = payment_lines_to_reconcile + inv_lines
        if all_lines:
            try:
                all_lines.reconcile()
            except Exception as e:
                raise UserError(f"Error al conciliar pagos con la factura: {str(e)}")
        return payment

    def _create_payment(self, contract, amount, journal_code):
        journal_id = self.env['account.journal'].search([('code', '=', journal_code)], limit=1)
        if not journal_id:
            raise UserError("No se encontró método de pago configurado para el código {}".format(journal_code))
        partner = contract.partner_id
        contract_ref = contract.contract_number
        payment = None
        if amount > 0:
            payment_method_line = journal_id.inbound_payment_method_line_ids[:1]
            if not payment_method_line:
                raise UserError("No se ha configurado un método de pago de entrada para el diario de caja.")

            payment = self.env['account.payment'].create({
                'payment_type': 'inbound',
                'partner_type': 'customer',
                'partner_id': partner.id,
                'amount': amount,
                'currency_id': contract.currency_id.id,
                'journal_id': journal_id.id,
                'payment_method_line_id': payment_method_line.id,
                'contract': contract_ref,
                'ref': f'Pago cuotas contrato {contract_ref}',
                'contract_id': contract.id,
            })
            payment.action_post()
        return payment

    def _get_income_account(self):
        account = self.env['account.account'].search(
            [('account_type', '=', 'income'), ('company_id', '=', self.env.company.id)], limit=1)
        if not account:
            account = self.env['account.account'].search(
                [('code', '=like', '4%'), ('company_id', '=', self.env.company.id)], limit=1)
        if not account:
            raise UserError("No se encontró una cuenta de ingresos configurada.")
        return account

    def _get_tax_account(self):
        account = self.env['account.account'].search(
            [('account_type', '=', 'liability_current'), ('name', 'ilike', 'impuesto'),
             ('company_id', '=', self.env.company.id)], limit=1)
        if not account:
            account = self.env['account.account'].search(
                [('code', '=like', '2%'), ('company_id', '=', self.env.company.id)], limit=1)
        if not account:
            account = self._get_income_account()
        return account

    def _ensure_payment_terms(self, invoice):
        if not invoice.invoice_payment_term_id:
            immediate_term = self.env.ref('account.account_payment_term_immediate', raise_if_not_found=False)
            if immediate_term:
                invoice.invoice_payment_term_id = immediate_term.id

    def adjust_value(self):
        view = self.env.ref('sale_subscription_isp.view_subscription_adjust_value_form')
        ctx = dict(self.env.context,
                   create=False,
                   edit=True,
                   delete=False)
        return {
            'type': 'ir.actions.act_window',
            'name': 'Mi formulario',
            'res_model': 'subscription.installment',
            'view_mode': 'form',
            'view_id': view.id,
            'target': 'new',
            'res_id': self.id,
            'context': ctx,
        }

    def assign_invoice(self):
        view = self.env.ref('sale_subscription_isp.view_subscription_assign_invoice_form')
        ctx = dict(self.env.context,
                   create=False,
                   edit=True,
                   delete=False)
        return {
            'type': 'ir.actions.act_window',
            'name': 'Mi formulario',
            'res_model': 'subscription.installment',
            'view_mode': 'form',
            'view_id': view.id,
            'target': 'new',
            'res_id': self.id,
            'context': ctx,
        }

    def _is_plan_installment(self):
        self.ensure_one()
        return (
            bool(self.name and self.name.startswith('2'))
            and not self.is_installation_fee
            and not self.is_overdue_fee
            and not (self.product_id and self.product_id.additional_service)
        )

    def _set_non_plan_adjusted_amount(self):
        """Adjust non-recurring installments without applying internet plan percentages."""
        self.ensure_one()
        amount = self.adjust_amount or 0.0
        if not amount:
            return

        self.amount_internet = 0.0
        self.amount_tv = 0.0
        self.amount_subsidy = 0.0

        product = self.product_id
        if not product and self.is_installation_fee:
            product = self.env['product.product'].search([('default_code', '=', 'PASUB')], limit=1)
        elif not product and self.is_overdue_fee:
            product = self.env['product.product'].search([('default_code', '=', 'MORA')], limit=1)

        iva_rate = product.taxes_id[:1].amount if product and product.taxes_id else 0.0
        iva_rate = self._get_effective_product_iva_rate(self.partner_id, product, iva_rate)

        tax_911_product = self.env['product.product'].search([('default_code', '=', '99')], limit=1)
        tax_red_cross_product = self.env['product.product'].search([('default_code', '=', '02')], limit=1)
        tax_911_rate = (
            (tax_911_product.lst_price or 0.0) / 100.0
            if product and product.include_911_tax else 0.0
        )
        tax_red_cross_rate = (
            (tax_red_cross_product.lst_price or 0.0) / 100.0
            if product and product.include_red_cross_tax else 0.0
        )

        tax_factor = 1 + (iva_rate / 100.0) + tax_911_rate + tax_red_cross_rate
        base_amount = amount / tax_factor if tax_factor else amount

        if self.product_id and self.product_id.additional_service:
            qty = self.product_qty or 1
            self.product_price = base_amount / qty

        self.amount_sop = base_amount
        self.tax_iva = base_amount * (iva_rate / 100.0)
        self.tax_911 = base_amount * tax_911_rate
        self.tax_red_cross = base_amount * tax_red_cross_rate
        self.amount_total = self.amount_sop + self.tax_iva + self.tax_911 + self.tax_red_cross

    @api.onchange('amount_total','adjust_amount')
    def _onchange_amount_total(self):
        for rec in self:
            if not rec.adjust_amount:
                continue

            if not rec._is_plan_installment():
                rec._set_non_plan_adjusted_amount()
                continue

            plan_id = rec.subscription_id.sale_plan_id
            if not plan_id:
                continue

            # Llamamos a la función pura del modelo del plan
            price_dict = plan_id._get_plan_price_dict(
                name=plan_id.name,
                amount=rec.adjust_amount,
                amount_duo=rec.adjust_amount,
                internet_percent=plan_id.internet_percent,
                sop_percent=plan_id.sop_percent,
                internet_percent_duo=plan_id.internet_percent_duo,
                sop_percent_duo=plan_id.sop_percent_duo,
                tv_percent=plan_id.tv_percent,
                tv_percent_duo=plan_id.tv_percent_duo,
                quintil_flag=rec.subscription_id.quintil_flag,
                quintil_id=rec.subscription_id.quintil_id,
                **rec.subscription_id._get_plan_component_tax_kwargs(plan_id),
            )
            if rec.subscription_id.plan_type in ['tv','simple']:
                rec.amount_tv = price_dict['simple']['tv_amount']
                rec.amount_internet = price_dict['simple']['internet_amount']
                rec.amount_sop = price_dict['simple']['sop_amount']
                rec.tax_iva = price_dict['simple']['iva']
                rec.tax_911 = price_dict['simple']['amount_911']
                rec.tax_red_cross = price_dict['simple']['amount_red_cross']
                rec.amount_total = price_dict['simple']['total']
            else:
                rec.amount_tv = price_dict['duo']['tv_amount_duo']
                rec.amount_internet = price_dict['duo']['internet_amount_duo']
                rec.amount_sop = price_dict['duo']['sop_amount_duo']
                rec.tax_iva = price_dict['duo']['iva_duo']
                rec.tax_911 = price_dict['duo']['amount_911_duo']
                rec.tax_red_cross = price_dict['duo']['amount_red_cross_duo']
                rec.amount_total = price_dict['duo']['total_duo']

    def action_open_installment_form(self):
        self.ensure_one()
        ctx = dict(self.env.context,
                   create=False,
                   edit=False,
                   delete=False)
        return {
            'type': 'ir.actions.act_window',
            'name': 'Detalle',
            'res_model': self._name,
            'res_id': self.id,
            'views': [(self.env.ref('sale_subscription_isp.view_subscription_installment_form').id, 'form')],
            'view_mode': 'form',
            'target': 'current',
            'context': ctx,
        }

    def set_paid_with_quintil(self):
        for record in self:
            record.paid_with_quintil = True

    def _get_oldest_unpaid_installment(self):
        """Devuelve la cuota pendiente/mora más antigua de este contrato."""
        self.ensure_one()
        domain = [
            ('contract_number', '=', self.contract_number),
            ('state', 'in', ['mora', 'pending']),
            ('start', '<=', fields.Date.today()),
        ]
        return self.search(domain, order='start ASC, id ASC', limit=1)

    def _check_is_oldest_unpaid(self):
        """Verifica si la cuota actual es la más antigua que debe pagar."""
        self.ensure_one()
        oldest = self._get_oldest_unpaid_installment()
        return oldest and oldest.id == self.id


    def unlink(self):
        for record in self:
            if record.state == 'paid':
                raise UserError("No se puede eliminar una cuota pagado.")

    def action_return(self):
        pass
