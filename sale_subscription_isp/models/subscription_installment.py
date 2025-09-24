from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import models, fields, api
from odoo.exceptions import UserError


class SubscriptionInstallment(models.Model):
    _name = "subscription.installment"
    _description = "Cuota de suscripción (pendiente/pagada)"

    name = fields.Char(string="No. Cuota", required=True)
    subscription_id = fields.Many2one(
        comodel_name='sale.order', string="Orden de subscripción", ondelete='cascade', required=True)
    contract_number = fields.Char(string="No. Contrato", required=True)
    partner_id = fields.Many2one('res.partner', string="Cliente", required=True)
    start = fields.Date(string="Desde", required=True)
    end = fields.Date(string="Hasta", required=True)
    due = fields.Date(string="Fecha de vencimiento", required=True)
    month_index = fields.Integer(string="Mes #", help="Mes ordinal desde inicio del contrato")
    amount_internet = fields.Monetary(string="Base Internet", currency_field='currency_id')
    amount_tv = fields.Monetary(string="Base TV", currency_field='currency_id')
    amount_subsidy = fields.Monetary(string="Subsidio estatal", currency_field='currency_id')
    tax_iva = fields.Monetary(string="IVA 13%", currency_field='currency_id')
    tax_911 = fields.Monetary(string="Impuesto 911", currency_field='currency_id')
    tax_red_cross = fields.Monetary(string="Cruz Roja", currency_field='currency_id')
    amount_total = fields.Monetary(string="Total cliente", currency_field='currency_id')
    currency_id = fields.Many2one('res.currency', string="Moneda", required=True,
                                  default=lambda self: self.env.company.currency_id)
    state = fields.Selection([
        ('pending', 'Pendiente'),
        ('paid', 'Pagada'),
        ('mora', 'En Mora'),
        ('cancelled', 'Cancelada')
    ], default='pending', required=True)
    invoice_id = fields.Many2one('account.move', string="Factura")
    payment_ref = fields.Char(string="Referencia de pago (banco)")
    external_reference = fields.Char(string="Referencia externa (opcional)")
    payment_date = fields.Date(string="Fecha de pago")
    amount_sop = fields.Monetary(string="Soporte", currency_field='currency_id')

    # NUEVOS CAMPOS PARA PROMOCIONES Y MORA
    promotion_discount_percent = fields.Float(string="% Descuento Aplicado",
                                              help="Porcentaje de descuento aplicado por promoción")
    promotion_discount_amount = fields.Monetary(string="Descuento Promocional", currency_field='currency_id',
                                                help="Monto del descuento aplicado")
    amount_before_promotion = fields.Monetary(string="Monto Original", currency_field='currency_id',
                                              help="Monto antes de aplicar promoción")
    is_installation_fee = fields.Boolean(string="Es cuota de instalación", compute="_compute_is_installation_fee",
                                         store=True)
    promotion_applied = fields.Boolean(string="Promoción Aplicada", default=False)
    is_courtesy = fields.Boolean(string="Es cortesía", related="subscription_id.courtesy", store=True)
    is_overdue_fee = fields.Boolean(string="Es cuota de mora", compute="_compute_is_overdue_fee", store=True)
    original_installment_id = fields.Many2one('subscription.installment', string="Cuota Original",
                                              help="Cuota original que generó esta mora")

    # NUEVO CAMPO PARA CONTROLAR CREACIÓN DE SERVICIOS
    service_task_created = fields.Boolean(string="Servicio Creado", default=False,
                                          help="Indica si ya se creó la tarea de servicio para esta instalación")

    _sql_constraints = [
        ('unique_subscription_due', 'unique(subscription_id, due)',
         'Ya existe una cuota para ese contrato y fecha.')
    ]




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

    def mark_as_paid(self, bank_ref=None, invoice=None):
        """Marcar cuota como pagada, linkear factura y referencia"""
        for rec in self:
            rec.payment_ref = bank_ref or rec.payment_ref
            if invoice:
                rec.invoice_id = invoice.id
            rec.payment_date = fields.Date.today()
            rec.state = 'paid'

            # Si es cuota de instalación y se marca como pagada, crear servicio
            if (rec.name == '100000' and
                    not rec.service_task_created):
                rec._create_installation_service()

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
                'user_ids': [(4, self.env.user.id)],
                'it_is_an_installation': True,
                'planned_date_begin': fields.Date.today(),
                'date_deadline': fields.Date.today() + timedelta(days=2),
                'subscription_service_address': self.partner_id.contact_address,
                'sale_order_id': record.subscription_id.id,
            })
            record.service_task_created = True

            return service_task

    @api.model
    def create(self, vals):
        """Sobrescribir create para calcular descuentos promocionales"""
        installment = super().create(vals)
        # installment._calculate_promotion_details()
        if (installment.name == '100000' and
                not installment.service_task_created):
            installment._create_installation_service()
        return installment

    def _calculate_promotion_details(self):
        """Calcular detalles de promoción para la cuota"""
        for record in self:
            if not record.subscription_id.promotion_id or record.is_installation_fee:
                continue

            subscription = record.subscription_id
            promotion = subscription.promotion_id

            if promotion.month_free:
                # Si es mes gratis, no hay descuento en cuotas individuales
                continue

            # Determinar si esta cuota debe tener descuento
            discount_percent = 0.0
            month_mapping = {
                'first_discount': {2: promotion.first_discount},
                'second_discount': {2: promotion.first_discount, 3: promotion.second_discount},
                'third_discount': {2: promotion.first_discount, 3: promotion.second_discount,
                                   4: promotion.third_discount},
                'fourth_discount': {2: promotion.first_discount, 3: promotion.second_discount,
                                    4: promotion.third_discount, 5: promotion.fourth_discount},
                'fifth_discount': {2: promotion.first_discount, 3: promotion.second_discount,
                                   4: promotion.third_discount, 5: promotion.fourth_discount,
                                   6: promotion.fifth_discount},
                'sixth_discount': {2: promotion.first_discount, 3: promotion.second_discount,
                                   4: promotion.third_discount, 5: promotion.fourth_discount,
                                   6: promotion.fifth_discount, 7: promotion.sixth_discount}
            }

            if subscription.promotion_month_to_apply in month_mapping:
                discounts = month_mapping[subscription.promotion_month_to_apply]
                if record.month_index in discounts:
                    discount_percent = discounts[record.month_index]

            if discount_percent > 0:
                # Recalcular monto con descuento
                original_amount = record.amount_total
                discount_amount = original_amount * (discount_percent / 100.0)
                new_total = original_amount - discount_amount

                record.write({
                    'amount_before_promotion': original_amount,
                    'promotion_discount_percent': discount_percent,
                    'promotion_discount_amount': discount_amount,
                    'amount_total': new_total,
                    'promotion_applied': True
                })

    def name_get(self):
        """Personalizar nombre mostrado"""
        result = []
        for record in self:
            if record.is_installation_fee:
                display_name = f"Instalación - {record.contract_number}"
            else:
                display_name = f"Cuota {record.month_index - 1:02d} - {record.contract_number} ({record.start.strftime('%b %Y')})"
            result.append((record.id, display_name))
        return result

    # @api.model
    def process_overdue_installments(self):
        """Función para procesar cuotas vencidas - ejecutada por cron"""
        today = fields.Date.today()

        # Buscar cuotas vencidas que aún están pendientes
        overdue_installments = self.search([
            ('state', '=', 'pending'),
            # ('due', '<', today),
            ('is_installation_fee', '=', False),  # No aplicar mora a instalaciones
            ('id', '=', self.id)
        ])

        processed_count = 0

        for installment in overdue_installments:
            # Verificar si ya existe una cuota de mora para esta cuota
            existing_mora = self.search([
                ('original_installment_id', '=', installment.id),
                ('is_overdue_fee', '=', True)
            ], limit=1)

            if existing_mora:
                continue
            if not installment.name:
                continue

            # Crear cuota de mora
            self._create_overdue_fee(installment)

            # Marcar cuota original como en mora
            installment.state = 'mora'

            # Marcar suscripción como cortada
            installment.subscription_id.subscription_state = '8_cut'

            processed_count += 1

        return processed_count

    def _create_overdue_fee(self, original_installment):
        """Crear cuota de mora para una cuota vencida"""
        # Obtener producto de mora
        mora_product = self.env['product.product'].search([('default_code', '=', 'MORA')], limit=1)
        if not mora_product:
            raise UserError("No se encontró el producto MORA. Debe configurarlo primero.")

        tax_rate_mora = mora_product.taxes_id[:1].amount if mora_product.taxes_id else 13.0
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
            'start': original_installment.due,  # Inicia desde la fecha de vencimiento original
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
            ('state', '=', 'mora')
        ])

    # DEF PARA PREVIW INVOICE
    def get_invoice_preview(self):
        for record in self:
            if record.invoice_id:
                html_preview = record.invoice_id.preview_invoice()
                return html_preview
