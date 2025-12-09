from odoo import api, models
import logging

_logger = logging.getLogger(__name__)

class ReportSaleOrderCableCaribe(models.AbstractModel):
    _name = 'report.cablecaribe.sale_order_cable_caribe_document'
    _description = 'Reporte CableCaribe Sale Order'

    def plan_exists(self, doc, line_name):
        plan = self.env['smartolt.plan'].search([('name', '=', line_name)], limit=1)
        return {
            'internet': plan.internet or 0.0,
            'tv': plan.tv or 0.0,
            'sop': plan.sop or 0.0,
            'tax_911': plan.tax_911 or 0.0,
            'tax_red_cross': plan.tax_red_cross or 0.0
        }

    def plan_internet(self, doc, line_name):
        """
        Devuelve SOLO el valor final de INTERNET para la línea (line_name)
        respetando el plan_type del pedido (doc).
        Comportamiento:
          - plan_type == 'duo'   -> usa internet_amount_duo (DUO)
          - plan_type == 'simple' or 'tv' -> usa internet_amount (SIMPLE/TV)
          - cualquier otro valor -> fallback a SIMPLE (se loguea warning)
        """
        # Obtener order de forma robusta
        if not doc:
            return 0.0
        try:
            order = doc[0] if hasattr(doc, 'ids') else doc
        except Exception:
            order = doc

        if not order or not line_name:
            _logger.debug("plan_internet: falta order o line_name (order=%s, line_name=%s)", getattr(order, 'id', None),
                          line_name)
            return 0.0

        line_name_norm = (line_name or '').strip()

        # Prioridad: sale_plan_id del pedido si existe
        plan = order.sale_plan_id if getattr(order, 'sale_plan_id', False) else None
        if plan:
            _logger.debug("plan_internet: usando sale_plan_id=%s para order %s", getattr(plan, 'id', None), order.id)
        else:
            # Intentos de búsqueda por name (exacto -> case-insensitive -> ilike)
            plan = self.env['smartolt.plan'].search([('name', '=', line_name_norm)], limit=1)
            if not plan:
                candidates = self.env['smartolt.plan'].search([('name', 'ilike', line_name_norm)])
                if candidates:
                    # preferir match exacto en lower() entre candidatos
                    for p in candidates:
                        if p.name and p.name.strip().lower() == line_name_norm.lower():
                            plan = p
                            break
                    if not plan:
                        plan = candidates[0]
                        _logger.warning(
                            "plan_internet: fallback ilike elegido plan.id=%s name='%s' para line_name='%s'",
                            plan.id, getattr(plan, 'name', None), line_name_norm)

        if not plan:
            _logger.warning("plan_internet: no se encontró smartolt.plan para line_name='%s' (order %s)",
                            line_name_norm, order.id)
            return 0.0

        # Monto base (ajusta si necesitas otro campo)
        amount = float(getattr(order, 'amount_total', 0.0) or 0.0)

        # Ejecutar cálculo puro del plan
        price_dict = plan._get_plan_price_dict(
            name=plan.name,
            amount=amount,
            amount_duo=amount,
            internet_percent=plan.internet_percent,
            sop_percent=plan.sop_percent,
            internet_percent_duo=plan.internet_percent_duo,
            sop_percent_duo=plan.sop_percent_duo,
            tv_percent=plan.tv_percent,
            tv_percent_duo=plan.tv_percent_duo,
            quintil_flag=bool(getattr(order, 'quintil_flag', False)),
            quintil_id=getattr(order, 'quintil_id', False),
        )

        # Normalizar plan_type y seleccionar valor correcto
        plan_type = (getattr(order, 'plan_type', '') or '').strip().lower()

        if plan_type == 'duo':
            internet_val = price_dict.get('duo', {}).get('internet_amount_duo')
            source = 'duo'
            if internet_val is None:
                internet_val = float(plan.internet_duo or 0.0)
        elif plan_type in ('simple', 'tv'):
            internet_val = price_dict.get('simple', {}).get('internet_amount')
            source = 'simple'
            if internet_val is None:
                internet_val = float(plan.internet or 0.0)
        else:
            # Fallback: usar SIMPLE por defecto, pero lo warn-eamos para que puedas ajustar si necesitas DUO.
            _logger.warning("plan_internet: plan_type desconocido '%s' en order %s — usando SIMPLE por fallback",
                            plan_type, order.id)
            internet_val = price_dict.get('simple', {}).get('internet_amount')
            source = 'fallback_simple'
            if internet_val is None:
                internet_val = float(plan.internet or 0.0)

        _logger.info(
            "plan_internet: order=%s line_name='%s' -> plan.id=%s name='%s' plan_type='%s' source='%s' amount=%s internet=%s",
            order.id, line_name_norm, plan.id, getattr(plan, 'name', None), plan_type, source, amount, internet_val
        )

        try:
            return float(internet_val or 0.0)
        except (TypeError, ValueError):
            _logger.exception("plan_internet: valor no numérico para plan '%s' order %s", line_name_norm, order.id)
            return 0.0

    @api.model
    def _get_report_values(self, docids, data=None):
        docs = self.env['sale.order'].browse(docids)
        service_map = [
            ('Internet', 'internet'),
            ('TV', 'tv'),
            ('Soporte', 'sop'),
            ('911', 'tax_911'),
            ('Cruz Roja', 'tax_red_cross'),
        ]
        return {
            'doc_ids': docids,
            'doc_model': 'sale.order',
            'docs': docs,
            'service_map': service_map,
            'plan_exists': self.plan_exists,
            'plan_internet': self.plan_internet,   # <-- exponemos el nuevo método
        }
