# -*- coding: utf-8 -*-
from odoo import api, models
import logging

_logger = logging.getLogger(__name__)


class ReportSaleOrderCableCaribe(models.AbstractModel):
    _name = 'report.cablecaribe.sale_order_cable_caribe_document'
    _description = 'Reporte CableCaribe Sale Order'

    def plan_exists(self, doc, line_name):
        """Retorna los valores crudos del plan. Prioriza sale_plan_id.name sobre line_name."""
        order = None
        try:
            order = doc[0] if hasattr(doc, 'ids') else doc
        except Exception:
            order = doc

        # Intentar usar sale_plan_id primero
        if order and getattr(order, 'sale_plan_id', False):
            plan = order.sale_plan_id
        else:
            # fallback al comportamiento anterior: búsqueda por name (exacto)
            plan = self.env['smartolt.plan'].search([('name', '=', line_name)], limit=1)
            if not plan:
                plan = self.env['smartolt.plan'].search([('name', 'ilike', (line_name or '').strip())], limit=1)

        if not plan:
            return {
                'internet': 0.0,
                'tv': 0.0,
                'sop': 0.0,
                'tax_911': 0.0,
                'tax_red_cross': 0.0
            }

        return {
            'internet': plan.internet or 0.0,
            'tv': plan.tv or 0.0,
            'sop': plan.sop or 0.0,
            'tax_911': plan.tax_911 or 0.0,
            'tax_red_cross': plan.tax_red_cross or 0.0
        }

    # ---------------------------------------------------------------------
    # Helper principal: usa sale_plan_id.name como fuente de verdad del plan
    # ---------------------------------------------------------------------
    def _get_plan_values(self, doc, line_name):
        """Devuelve dict con keys:
           name_norm, internet, tv, sop, tax_911, tax_red_cross, subtotal, iva, tax_rate, tax_factor, total
           - Prioridad: sale_plan_id (y su .name) como origen del plan y del plan_type
           - Fallback: buscar smartolt.plan por line_name (exacto -> ilike)
        """
        # valores por defecto
        defaults = {
            'name_norm': (line_name or '').strip(),
            'internet': 0.0, 'tv': 0.0, 'sop': 0.0,
            'tax_911': 0.0, 'tax_red_cross': 0.0,
            'subtotal': 0.0, 'iva': 0.0, 'tax_rate': 0.0, 'tax_factor': 1.0, 'total': 0.0,
        }

        if not doc:
            return defaults

        try:
            order = doc[0] if hasattr(doc, 'ids') else doc
        except Exception:
            order = doc

        if not order:
            return defaults

        # --- Determinar name de plan a usar ---
        plan = order.sale_plan_id if getattr(order, 'sale_plan_id', False) else None
        plan_name_source = ''
        if plan and getattr(plan, 'name', False):
            plan_name_source = (plan.name or '').strip()
        else:
            # si no tenemos sale_plan_id, usar line_name como before
            plan_name_source = (line_name or '').strip()
            # intentar buscar plan si no existe sale_plan_id
            if not plan_name_source:
                return defaults
            plan = self.env['smartolt.plan'].search([('name', '=', plan_name_source)], limit=1)
            if not plan:
                plan = self.env['smartolt.plan'].search([('name', 'ilike', plan_name_source)], limit=1)
            # si encontramos plan por búsqueda, actualizar plan_name_source con plan.name real
            if plan and getattr(plan, 'name', False):
                plan_name_source = (plan.name or '').strip()

        name_norm = plan_name_source
        defaults['name_norm'] = name_norm

        if not plan:
            _logger.warning("_get_plan_values: no se encontró smartolt.plan para '%s' (order %s)",
                            name_norm, getattr(order, 'id', None))
            return defaults

        # --- Determinar plan_type a partir del texto del plan (sale_plan_id.name) ---
        pn = (name_norm or '').lower()
        # reglas simples para inferir:
        if ('internet' in pn) and ('catv' in pn or 'tv' in pn or ('+' in pn and 'catv' in pn)):
            # ejemplo: "Internet + CATV" o "Internet y CATV"
            plan_type = 'duo'
        elif 'internet' in pn and 'catv' not in pn:
            plan_type = 'simple'
        elif 'catv' in pn or 'tv' in pn:
            plan_type = 'tv'
        else:
            # fallback: si existe order.plan_type usarlo, si no, asumir simple
            plan_type = ((getattr(order, 'plan_type', '') or '').strip().lower()) or 'simple'
            _logger.warning("_get_plan_values: no pudo inferir plan_type de '%s', fallback a '%s' (order %s)",
                            name_norm, plan_type, getattr(order, 'id', None))

        # Obtener amount real usado para _get_plan_price_dict
        amount = float(getattr(order, 'amount_total', 0.0) or 0.0)

        # Llamar al helper puro del plan (si existe) para obtener tax_rate y valores calculados.
        # Si price_dict no incluye tax_factor, lo calculamos a partir de tax_rate.
        try:
            price_dict = plan._get_plan_price_dict(
                name=plan.name,
                amount=amount,
                amount_duo=amount,
                internet_percent=getattr(plan, 'internet_percent', 0.0),
                sop_percent=getattr(plan, 'sop_percent', 0.0),
                internet_percent_duo=getattr(plan, 'internet_percent_duo', 0.0),
                sop_percent_duo=getattr(plan, 'sop_percent_duo', 0.0),
                tv_percent=getattr(plan, 'tv_percent', 0.0),
                tv_percent_duo=getattr(plan, 'tv_percent_duo', 0.0),
                quintil_flag=bool(getattr(order, 'quintil_flag', False)),
                quintil_id=getattr(order, 'quintil_id', False),
            ) or {}
        except Exception as e:
            _logger.exception("_get_plan_values: error llamando _get_plan_price_dict para plan %s: %s", getattr(plan, 'id', None), e)
            price_dict = {}

        # Reconstruir tax_rate / tax_factor de forma robusta
        tax_rate = float(price_dict.get('tax_rate', 0.0) or 0.0)
        tax_factor = float(price_dict.get('tax_factor', 0.0) or (1.0 + tax_rate / 100.0))

        # === CAMPOS BASE ===
        if plan_type == 'duo':
            internet = float(plan.internet_duo or 0.0)
            tv = float(plan.tv_duo or 0.0)
            sop = float(plan.sop_duo or plan.sop or 0.0)
            tax_911 = float(plan.tax_911_duo or plan.tax_911 or 0.0)
            tax_red_cross = float(plan.tax_red_cross_duo or plan.tax_red_cross or 0.0)

            # === NUEVO: SUBTOTAL / IVA DUO ===
            subtotal = float(plan.subtotal_duo or 0.0)
            iva = float(plan.iva_duo or 0.0)
            total = float(plan.total_duo or 0.0)

            src = 'duo'
        else:
            internet = float(plan.internet or 0.0)
            tv = float(plan.tv or 0.0)
            sop = float(plan.sop or 0.0)
            tax_911 = float(plan.tax_911 or 0.0)
            tax_red_cross = float(plan.tax_red_cross or 0.0)

            # === NUEVO: SUBTOTAL / IVA SIMPLE ===
            subtotal = float(plan.subtotal or 0.0)
            iva = float(plan.iva or 0.0)
            total = float(plan.total or 0.0)

            src = 'simple'

        _logger.info(
            "[PLAN DEBUG] order=%s plan_name='%s' inferred_type=%s src=%s "
            "internet=%.2f tv=%.2f sop=%.2f tax911=%.2f redcross=%.2f subtotal=%.2f iva=%.2f tax_rate=%.4f tax_factor=%.4f total=%.2f",
            getattr(order, 'id', None), name_norm, plan_type, src,
            internet, tv, sop, tax_911, tax_red_cross,
            subtotal, iva, tax_rate, tax_factor, total
        )

        return {
            'name_norm': name_norm,
            'internet': internet,
            'tv': tv,
            'sop': sop,
            'tax_911': tax_911,
            'tax_red_cross': tax_red_cross,
            'subtotal': subtotal,
            'iva': iva,
            'tax_rate': tax_rate,
            'tax_factor': tax_factor,
            'total': total,
        }

    # ---------------------------------------------------------------------
    # Wrappers públicos (API para QWeb)
    # ---------------------------------------------------------------------
    def plan_name_norm(self, doc, line_name):
        return self._get_plan_values(doc, line_name).get('name_norm', '')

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

    def plan_subtotal(self, doc, line_name):
        return self._get_plan_values(doc, line_name).get('subtotal', 0.0)

    def plan_iva(self, doc, line_name):
        return self._get_plan_values(doc, line_name).get('iva', 0.0)

    def plan_tax_factor(self, doc, line_name):
        return self._get_plan_values(doc, line_name).get('tax_factor', 1.0)

    def plan_tax_rate(self, doc, line_name):
        return self._get_plan_values(doc, line_name).get('tax_rate', 0.0)

    def plan_total(self, doc, line_name):
        """Wrapper que devuelve el total final del plan dependiendo si es simple/tv (total) o duo (total_duo)."""
        return self._get_plan_values(doc, line_name).get('total', 0.0)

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
            'plan_name_norm': self.plan_name_norm,
            'plan_exists': self.plan_exists,
            'plan_internet': self.plan_internet,
            'plan_tv': self.plan_tv,
            'plan_sop': self.plan_sop,
            'plan_911': self.plan_911,
            'plan_red_cross': self.plan_red_cross,
            'plan_subtotal': self.plan_subtotal,
            'plan_iva': self.plan_iva,
            'plan_tax_factor': self.plan_tax_factor,
            'plan_tax_rate': self.plan_tax_rate,
            'plan_total': self.plan_total,
        }
