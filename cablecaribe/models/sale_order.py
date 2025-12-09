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

    # ---------------------------------------------------------------------
    # Helper privado que devuelve los valores calculados para Internet,TV y Soporte
    # ---------------------------------------------------------------------
    def _get_plan_values(self, doc, line_name):
        """
        Retorna {'internet': float, 'tv': float}
        - Validaciones: prioridad sale_plan_id, búsqueda exacta por name, ilike fallback
        - Llama plan._get_plan_price_dict(...) y elige los valores correctos según plan_type
        - Siempre devuelve floats (fallback 0.0) y registra logs útiles para depuración
        """
        # Validaciones básicas y obtención del order
        if not doc or not line_name:
            return {'internet': 0.0, 'tv': 0.0}
        try:
            order = doc[0] if hasattr(doc, 'ids') else doc
        except Exception:
            order = doc

        if not order:
            return {'internet': 0.0, 'tv': 0.0}

        line_name_norm = (line_name or '').strip()
        if not line_name_norm:
            return {'internet': 0.0, 'tv': 0.0}

        # 1) Prioridad: order.sale_plan_id
        plan = order.sale_plan_id if getattr(order, 'sale_plan_id', False) else None
        if plan:
            _logger.debug("_get_plan_values: usando sale_plan_id=%s para order %s", getattr(plan, 'id', None), order.id)
        else:
            # 2) exact match por name
            plan = self.env['smartolt.plan'].search([('name', '=', line_name_norm)], limit=1)
            if not plan:
                # 3) ilike fallback
                candidates = self.env['smartolt.plan'].search([('name', 'ilike', line_name_norm)])
                if candidates:
                    # intentar escoger el que coincida exactamente en lower() entre candidatos
                    for p in candidates:
                        try:
                            if p.name and p.name.strip().lower() == line_name_norm.lower():
                                plan = p
                                break
                        except Exception:
                            continue
                    if not plan:
                        plan = candidates[0]
                        _logger.warning(
                            "_get_plan_values: fallback ilike elegido plan.id=%s name='%s' para line_name='%s'",
                            plan.id, getattr(plan, 'name', None), line_name_norm
                        )

        if not plan:
            _logger.warning("_get_plan_values: no se encontró smartolt.plan para line_name='%s' (order %s)",
                            line_name_norm, getattr(order, 'id', None))
            return {'internet': 0.0, 'tv': 0.0}

        # Monto base para el cálculo (ajusta si necesitas otro campo)
        amount = float(getattr(order, 'amount_total', 0.0) or 0.0)

        # Llamada a la función pura del plan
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

        # Normalizar plan_type
        plan_type = (getattr(order, 'plan_type', '') or '').strip().lower()

        # Selección Internet
        if plan_type == 'duo':
            internet_val = price_dict.get('duo', {}).get('internet_amount_duo')
            if internet_val is None:
                internet_val = float(getattr(plan, 'internet_duo', 0.0))
            internet_source = 'duo'
        else:
            internet_val = price_dict.get('simple', {}).get('internet_amount')
            if internet_val is None:
                internet_val = float(getattr(plan, 'internet', 0.0))
            internet_source = 'simple'

        # Selección TV
        if plan_type == 'duo':
            tv_val = price_dict.get('duo', {}).get('tv_amount_duo')
            if tv_val is None:
                tv_val = float(getattr(plan, 'tv_duo', None) or getattr(plan, 'tv', 0.0))
            tv_source = 'duo'
        else:
            tv_val = price_dict.get('simple', {}).get('tv_amount')
            if tv_val is None:
                tv_val = float(getattr(plan, 'tv', 0.0))
            tv_source = 'simple'

        # Selección Soporte
        if plan_type == 'duo':
            sop_val = price_dict.get('duo', {}).get('sop_amount_duo')
            if sop_val is None:
                sop_val = float(getattr(plan, 'sop_duo', None) or getattr(plan, 'sop', 0.0))
            sop_source = 'duo'
        else:
            sop_val = price_dict.get('simple', {}).get('sop_amount')
            if sop_val is None:
                sop_val = float(getattr(plan, 'sop', 0.0))
            sop_source = 'simple'

        # Log compacto para depuración
        _logger.info(
            "_get_plan_values: order=%s line_name='%s' -> plan.id=%s name='%s' plan_type=%s internet(%s)=%s tv(%s)=%s sop(%s)=%s",
            getattr(order, 'id', None), line_name_norm, plan.id, getattr(plan, 'name', None), plan_type,
            internet_source, internet_val, tv_source, tv_val, sop_source, sop_val
        )

        try:
            return {'internet': float(internet_val or 0.0), 'tv': float(tv_val or 0.0), 'sop': float(sop_val or 0.0)}
        except (TypeError, ValueError):
            _logger.exception("_get_plan_values: valores no numéricos para plan '%s' order %s", line_name_norm, getattr(order, 'id', None))
            return {'internet': 0.0, 'tv': 0.0, 'sop': 0.0}

    # ---------------------------------------------------------------------
    # plan_internet delega en helper
    # ---------------------------------------------------------------------
    def plan_internet(self, doc, line_name):
        vals = self._get_plan_values(doc, line_name)
        return vals.get('internet', 0.0)

    # ---------------------------------------------------------------------
    # plan_tv delega en helper
    # ---------------------------------------------------------------------
    def plan_tv(self, doc, line_name):
        vals = self._get_plan_values(doc, line_name)
        return vals.get('tv', 0.0)

    # ---------------------------------------------------------------------
    # plan_sop delega en helper
    # ---------------------------------------------------------------------
    def plan_sop(self, doc, line_name):
        vals = self._get_plan_values(doc, line_name)
        return vals.get('sop', 0.0)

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
            'plan_internet': self.plan_internet,
            'plan_tv': self.plan_tv,
            'plan_sop': self.plan_sop,
        }
