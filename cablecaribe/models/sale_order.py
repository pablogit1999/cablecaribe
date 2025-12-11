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
        if not doc or not line_name:
            return {
                'internet': 0.0, 'tv': 0.0, 'sop': 0.0,
                'tax_911': 0.0, 'tax_red_cross': 0.0,
                'subtotal': 0.0, 'iva': 0.0, 'tax_factor': 0.0,
            }

        try:
            order = doc[0] if hasattr(doc, 'ids') else doc
        except Exception:
            order = doc

        if not order:
            return {
                'internet': 0.0, 'tv': 0.0, 'sop': 0.0,
                'tax_911': 0.0, 'tax_red_cross': 0.0,
                'subtotal': 0.0, 'iva': 0.0, 'tax_factor': 0.0,
            }

        name_norm = (line_name or '').strip()
        if not name_norm:
            return {
                'internet': 0.0, 'tv': 0.0, 'sop': 0.0,
                'tax_911': 0.0, 'tax_red_cross': 0.0,
                'subtotal': 0.0, 'iva': 0.0, 'tax_factor': 0.0,
            }

        plan = order.sale_plan_id if getattr(order, 'sale_plan_id', False) else None

        if not plan:
            plan = self.env['smartolt.plan'].search([('name', '=', name_norm)], limit=1)
            if not plan:
                candidates = self.env['smartolt.plan'].search([('name', 'ilike', name_norm)], limit=1)
                if candidates:
                    plan = candidates

        if not plan:
            _logger.warning("_get_plan_values: no se encontró smartolt.plan para '%s' (order %s)",
                            name_norm, getattr(order, 'id', None))
            return {
                'internet': 0.0, 'tv': 0.0, 'sop': 0.0,
                'tax_911': 0.0, 'tax_red_cross': 0.0,
                'subtotal': 0.0, 'iva': 0.0, 'tax_factor': 0.0,
            }

        plan_type = (getattr(order, 'plan_type', '') or '').strip().lower()

        # --- NUEVA LÍNEA: obtener amount usado por _get_plan_price_dict
        amount = float(getattr(order, 'amount_total', 0.0) or 0.0)

        # --- NUEVAS LÍNEAS: llamar _get_plan_price_dict para obtener tax_factor en runtime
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
        )
        tax_factor = float(price_dict.get('tax_factor', 0.0))  # <-- aquí tienes el tax_factor exacto en tiempo de ejecución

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

            src = 'simple'

        # === LOG COMPLETO PARA DEBUG ===
        _logger.info(
            "[PLAN DEBUG] order=%s name='%s' type=%s src=%s "
            "internet=%.2f tv=%.2f sop=%.2f tax911=%.2f redcross=%.2f subtotal=%.2f iva=%.2f tax_factor=%.2f",
            getattr(order, 'id', None), name_norm, plan_type, src,
            internet, tv, sop, tax_911, tax_red_cross,
            subtotal, iva, tax_factor
        )

        return {
            'internet': internet,
            'tv': tv,
            'sop': sop,
            'tax_911': tax_911,
            'tax_red_cross': tax_red_cross,
            'subtotal': subtotal,
            'iva': iva,
            'tax_factor': tax_factor,   # <-- devuelvo también tax_factor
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

    def plan_subtotal(self, doc, line_name):
        return self._get_plan_values(doc, line_name).get('subtotal', 0.0)

    def plan_iva(self, doc, line_name):
        return self._get_plan_values(doc, line_name).get('iva', 0.0)

    def plan_tax_factor(self, doc, line_name):
        return self._get_plan_values(doc, line_name).get('tax_factor', 0.0)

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
            'plan_subtotal': self.plan_subtotal,
            'plan_iva': self.plan_iva,
            'plan_tax_factor': self.plan_tax_factor,
        }
