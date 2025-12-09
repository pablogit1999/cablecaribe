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
    # Helper reducido que devuelve internet/tv/sop/taxes según plan_type y name
    # ---------------------------------------------------------------------
    def _get_plan_values(self, doc, line_name):
        """
        Retorna dict con claves: 'internet','tv','sop','tax_911','tax_red_cross'
        Prioridad de búsqueda:
          1) order.sale_plan_id
          2) exact match por name
          3) ilike fallback (primer candidato)
        Utiliza los campos ya calculados en smartolt.plan:
          internet / internet_duo, tv / tv_duo, sop / sop_duo, tax_911 / tax_911_duo, tax_red_cross / tax_red_cross_duo
        Siempre devuelve floats (fallback 0.0).
        """
        # Validaciones y obtención del pedido (order)
        if not doc or not line_name:
            return {'internet': 0.0, 'tv': 0.0, 'sop': 0.0, 'tax_911': 0.0, 'tax_red_cross': 0.0}
        try:
            order = doc[0] if hasattr(doc, 'ids') else doc
        except Exception:
            order = doc
        if not order:
            return {'internet': 0.0, 'tv': 0.0, 'sop': 0.0, 'tax_911': 0.0, 'tax_red_cross': 0.0}

        name_norm = (line_name or '').strip()
        if not name_norm:
            return {'internet': 0.0, 'tv': 0.0, 'sop': 0.0, 'tax_911': 0.0, 'tax_red_cross': 0.0}

        # 1) Prioridad: sale_plan_id del pedido
        plan = order.sale_plan_id if getattr(order, 'sale_plan_id', False) else None

        # 2) Si no existe sale_plan_id, buscar por name (exacto -> ilike)
        if not plan:
            plan = self.env['smartolt.plan'].search([('name', '=', name_norm)], limit=1)
            if not plan:
                candidates = self.env['smartolt.plan'].search([('name', 'ilike', name_norm)], limit=1)
                if candidates:
                    plan = candidates

        if not plan:
            _logger.warning("_get_plan_values: no se encontró smartolt.plan para '%s' (order %s)", name_norm,
                            getattr(order, 'id', None))
            return {'internet': 0.0, 'tv': 0.0, 'sop': 0.0, 'tax_911': 0.0, 'tax_red_cross': 0.0}

        # Normalizar plan_type
        plan_type = (getattr(order, 'plan_type', '') or '').strip().lower()

        # Usar los campos crudos (ya calculados) en smartolt.plan según tipo
        if plan_type == 'duo':
            internet = float(getattr(plan, 'internet_duo', 0.0) or 0.0)
            tv = float(getattr(plan, 'tv_duo', 0.0) or 0.0)
            sop = float(getattr(plan, 'sop_duo', None) or getattr(plan, 'sop', 0.0) or 0.0)
            tax_911 = float(getattr(plan, 'tax_911_duo', None) or getattr(plan, 'tax_911', 0.0) or 0.0)
            tax_red_cross = float(getattr(plan, 'tax_red_cross_duo', None) or getattr(plan, 'tax_red_cross', 0.0) or 0.0)
            src = 'duo'
        else:
            # simple / tv / fallback
            internet = float(getattr(plan, 'internet', 0.0) or 0.0)
            tv = float(getattr(plan, 'tv', 0.0) or 0.0)
            sop = float(getattr(plan, 'sop', 0.0) or 0.0)
            tax_911 = float(getattr(plan, 'tax_911', 0.0) or 0.0)
            tax_red_cross = float(getattr(plan, 'tax_red_cross', 0.0) or 0.0)
            src = 'simple'

        _logger.debug(
            "_get_plan_values: order=%s name='%s' -> plan.id=%s plan_type=%s src=%s internet=%s tv=%s sop=%s tax_911=%s tax_red_cross=%s",
            getattr(order, 'id', None), name_norm, getattr(plan, 'id', None), plan_type, src,
            internet, tv, sop, tax_911, tax_red_cross
        )

        return {
            'internet': internet,
            'tv': tv,
            'sop': sop,
            'tax_911': tax_911,
            'tax_red_cross': tax_red_cross,
        }

    # ---------------------------------------------------------------------
    # Wrappers públicos (API para QWeb)
    # ---------------------------------------------------------------------
    def plan_internet(self, doc, line_name):
        return self._get_plan_values(doc, line_name).get('internet', 0.0)

    def plan_tv(self, doc, line_name):
        return self._get_plan_values(doc, line_name).get('tv', 0.0)

    def plan_sop(self, doc, line_name):
        return self._get_plan_values(doc, line_name).get('sop', 0.0)

    def plan_911(self, doc, line_name):
        return self._get_plan_values(doc, line_name).get('tax_911', 0.0)

    def plan_red_cross(self, doc, line_name):
        return self._get_plan_values(doc, line_name).get('tax_red_cross', 0.0)

    @api.model
    def _get_report_values(self, docids, data=None):
        # Exponer siempre service_map y wrappers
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
            'plan_911': self.plan_911,
            'plan_red_cross': self.plan_red_cross,
        }
