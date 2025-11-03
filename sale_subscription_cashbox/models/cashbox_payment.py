# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import UserError

class MwCashboxPayment(models.Model):
    _inherit = "mw.cashbox.payment"

    contract_id = fields.Many2one("sale.subscription", string="Contrato de Suscripción")
    fsm_order_ref = fields.Char("Orden FSM/Task")
    smartolt_response = fields.Text("Respuesta SmartOLT")

    def write(self, vals):
        res = super().write(vals)
        if any(k in vals for k in ("payment_id","move_id","price_unit","quantity","contract_id","concept")):
            self._after_payment_automations()
        return res

    def _after_payment_automations(self):
        for rec in self:
            if rec.concept == "mensualidad" and rec.contract_id:
                sub = rec.contract_id.sudo()
                next_date = sub.recurring_next_date or fields.Date.context_today(self)
                next_date = fields.Date.add(next_date, months=1)
                sub.recurring_next_date = next_date
                try:
                    if getattr(sub, "stage_id", False) and getattr(sub.stage_id, "category", False) in ("closed", "lost"):
                        active_stage = self.env["sale.subscription.stage"].search([("category","=","progress")], limit=1)
                        if active_stage:
                            sub.stage_id = active_stage.id
                except Exception:
                    pass
                if sub.olt_service_id:
                    resp = self.env["smartolt.api"].enable_service(sub.olt_service_id, company=sub.company_id)
                    rec.smartolt_response = str(resp)
                    try:
                        sub.message_post(body=_("SmartOLT enable/unblock ejecutado: %s") % (rec.smartolt_response,))
                    except Exception:
                        pass
            if rec.concept == "tvbox" and rec.contract_id and rec.product_id:
                self._add_subscription_line(rec)
            if rec.concept == "traslado":
                self._create_fsm_or_task(rec)

    def _add_subscription_line(self, rec):
        try:
            rec.contract_id.write({
                "recurring_invoice_line_ids": [(0,0,{
                    "product_id": rec.product_id.id,
                    "quantity": rec.quantity or 1.0,
                    "price_unit": rec.price_unit or 0.0,
                })]
            })
            rec.contract_id.message_post(body=_("Se añadió TV Box a la suscripción desde caja."))
        except Exception as e:
            raise UserError(_("No se pudo añadir la línea de suscripción: %s") % e)

    def _create_fsm_or_task(self, rec):
        env = self.env
        ref = False
        try:
            if "fsm.order" in env.registry.models:
                order = env["fsm.order"].create({
                    "name": _("Traslado por cobro %s") % (rec.id,),
                    "customer_id": rec.partner_id.id,
                    "description": _("Servicio de traslado de equipo"),
                })
                ref = f"fsm.order:{order.id}"
            else:
                Task = env["project.task"]
                vals = {
                    "name": _("Traslado por cobro %s") % (rec.id,),
                    "partner_id": rec.partner_id.id,
                    "description": _("Servicio de traslado de equipo"),
                }
                if "is_fsm" in Task._fields:
                    vals["is_fsm"] = True
                task = Task.create(vals)
                ref = f"project.task:{task.id}"
        except Exception as e:
            raise UserError(_("No se pudo crear la orden de traslado: %s") % e)
        rec.fsm_order_ref = ref
