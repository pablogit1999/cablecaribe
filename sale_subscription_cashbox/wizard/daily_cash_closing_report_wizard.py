from datetime import datetime, time, timedelta
from io import BytesIO
import base64

import pytz

from odoo import _, fields, models
from odoo.exceptions import UserError


class DailyCashClosingReportWizard(models.TransientModel):
    _name = "daily.cash.closing.report.wizard"
    _description = "Reporte diario de cierre de caja"

    report_date = fields.Date(
        string="Fecha de cierre",
        required=True,
        default=fields.Date.context_today,
    )

    def action_export_xlsx(self):
        self.ensure_one()
        try:
            import xlsxwriter
        except Exception:
            raise UserError(_("El servidor no tiene instalado xlsxwriter. Instálelo para exportar a XLSX."))

        sessions = self._get_sessions_for_date()
        if not sessions:
            raise UserError(_("No hay sesiones cerradas o contabilizadas para la fecha seleccionada."))

        output = BytesIO()
        workbook = xlsxwriter.Workbook(output, {"in_memory": True})
        worksheet = workbook.add_worksheet("Cierre diario")

        formats = self._get_formats(workbook)
        session_rows = self._build_session_rows(sessions)
        bank_breakdown_rows = self._build_bank_breakdown_rows(sessions)
        transfer_rows = self._build_transfer_rows(sessions)
        cheque_rows = self._build_cheque_rows(sessions)

        self._setup_layout(worksheet)
        self._write_header(worksheet, formats)
        self._write_sessions_block(worksheet, formats, session_rows)
        next_row = self._write_bank_breakdown_block(
            worksheet,
            formats,
            bank_breakdown_rows,
            transfer_rows,
            cheque_rows,
        )
        worksheet.freeze_panes(4, 0)
        worksheet.set_landscape()
        worksheet.fit_to_pages(1, 0)
        worksheet.repeat_rows(0, 3)
        worksheet.print_area(0, 0, max(next_row, 1), 9)

        workbook.close()
        output.seek(0)
        attachment = self.env["ir.attachment"].create({
            "name": f"Cierre_diario_{self.report_date}.xlsx",
            "type": "binary",
            "datas": base64.b64encode(output.read()),
            "res_model": self._name,
            "res_id": self.id,
            "mimetype": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        })
        return {
            "type": "ir.actions.act_url",
            "url": f"/web/content/{attachment.id}?download=1",
            "target": "self",
        }

    def _get_sessions_for_date(self):
        self.ensure_one()
        tz_name = self.env.user.tz or self.env.company.partner_id.tz or "UTC"
        tz = pytz.timezone(tz_name)
        start_local = tz.localize(datetime.combine(self.report_date, time.min))
        end_local = start_local + timedelta(days=1)
        start_utc = start_local.astimezone(pytz.UTC).replace(tzinfo=None)
        end_utc = end_local.astimezone(pytz.UTC).replace(tzinfo=None)
        return self.env["cashbox.session"].search([
            ("state", "in", ["closed", "posted"]),
            ("date_close", ">=", fields.Datetime.to_string(start_utc)),
            ("date_close", "<", fields.Datetime.to_string(end_utc)),
        ], order="user_id, date_close, id")

    def _build_session_rows(self, sessions):
        rows = []
        for session in sessions:
            payments = session.payment_ids.filtered(lambda p: p.state == "posted")
            cash_total = sum(payments.filtered(lambda p: p.journal_id.type == "cash").mapped("amount"))
            check_total = sum(payments.filtered(lambda p: p.journal_id.is_check).mapped("amount"))
            card_total = sum(payments.filtered(lambda p: p.journal_id.is_tc).mapped("amount"))
            transfer_total = sum(payments.filtered(lambda p: p.journal_id.is_bank_transfer).mapped("amount"))
            invoice_total = sum(session.invoice_ids.filtered(
                lambda m: m.state == "posted" and m.move_type == "out_invoice"
            ).mapped("amount_total"))
            expenses_total = sum(session.expenses_ids.mapped("amount"))
            total_collected = cash_total + check_total + card_total + invoice_total + transfer_total
            rows.append({
                "cashbox": session.user_id.display_name or session.name,
                "cash": cash_total,
                "checks": check_total,
                "card": card_total,
                "invoices": invoice_total,
                "transfers": transfer_total,
                "expenses": expenses_total,
                "total_collected": total_collected,
                "difference": session.difference,
                "observations": "",
            })
        return rows

    def _build_bank_breakdown_rows(self, sessions):
        denominations = [
            ("Billetes CRC 20,000", "b_20k_amount", 20000),
            ("Billetes CRC 10,000", "b_10k_amount", 10000),
            ("Billetes CRC 5,000", "b_5k_amount", 5000),
            ("Billetes CRC 2,000", "b_2k_amount", 2000),
            ("Billetes CRC 1,000", "b_1k_amount", 1000),
            ("Monedas CRC 500", "b_500_amount", 500),
            ("Monedas CRC 100", "b_100_amount", 100),
            ("Monedas CRC 50", "b_50_amount", 50),
            ("Monedas CRC 25", "b_25_amount", 25),
            ("Monedas CRC 10", "b_10_amount", 10),
            ("Monedas CRC 5", "b_5_amount", 5),
        ]
        rows = []
        for label, field_name, unit_value in denominations:
            quantity = sum(sessions.mapped(field_name))
            rows.append({
                "label": label,
                "quantity": quantity,
                "total": quantity * unit_value,
            })
        return rows

    def _build_transfer_rows(self, sessions):
        rows = []
        for session in sessions:
            payments = session.payment_ids.filtered(
                lambda p: p.state == "posted" and (p.journal_id.is_bank_transfer or p.journal_id.is_tc)
            )
            for payment in payments:
                rows.append({
                    "cashbox": session.user_id.display_name or session.name,
                    "document": payment.ref or payment.name or payment.payment_reference or "",
                    "amount": payment.amount,
                })
        return rows

    def _build_cheque_rows(self, sessions):
        rows = []
        for session in sessions:
            payments = session.payment_ids.filtered(lambda p: p.state == "posted" and p.journal_id.is_check)
            for payment in payments:
                rows.append({
                    "label": payment.ref or payment.name or _("Cheque"),
                    "amount": payment.amount,
                })
        return rows

    def _get_formats(self, workbook):
        return {
            "title": workbook.add_format({
                "bold": True,
                "align": "center",
                "valign": "vcenter",
                "font_size": 14,
                "bg_color": "#D9EAD3",
                "border": 1,
            }),
            "label": workbook.add_format({
                "bold": True,
                "border": 1,
                "bg_color": "#F3F3F3",
            }),
            "header": workbook.add_format({
                "bold": True,
                "align": "center",
                "valign": "vcenter",
                "text_wrap": True,
                "border": 1,
                "bg_color": "#B6D7A8",
            }),
            "text": workbook.add_format({"border": 1}),
            "text_center": workbook.add_format({"border": 1, "align": "center"}),
            "money": workbook.add_format({"border": 1, "num_format": "#,##0.00"}),
            "total_label": workbook.add_format({
                "bold": True,
                "border": 1,
                "bg_color": "#D9EAD3",
            }),
            "total_money": workbook.add_format({
                "bold": True,
                "border": 1,
                "bg_color": "#D9EAD3",
                "num_format": "#,##0.00",
            }),
            "section": workbook.add_format({
                "bold": True,
                "border": 1,
                "bg_color": "#FCE5CD",
            }),
            "date": workbook.add_format({
                "border": 1,
                "num_format": "dd/mm/yyyy",
            }),
        }

    def _setup_layout(self, worksheet):
        worksheet.set_column("A:A", 24)
        worksheet.set_column("B:I", 14)
        worksheet.set_column("J:J", 24)
        worksheet.set_column("F:F", 18)
        worksheet.set_column("G:G", 18)
        worksheet.set_column("H:H", 14)

    def _write_header(self, worksheet, formats):
        worksheet.merge_range("B1:H1", "Informe de cierre operativo", formats["title"])
        worksheet.write("A2", "Fecha:", formats["label"])
        worksheet.write_datetime(
            "B2",
            datetime.combine(self.report_date, time.min),
            formats["date"],
        )
        worksheet.write("C2", "Responsable del cierre:", formats["label"])
        worksheet.merge_range("D2:H2", self.env.user.display_name or "", formats["text"])

    def _write_sessions_block(self, worksheet, formats, session_rows):
        headers = [
            "Caja",
            "Efectivo",
            "Cheques",
            "Datáfono",
            "Facturas",
            "Transferencias",
            "Retiros/Egresos",
            "Total cobrado",
            "Diferencia",
            "Observaciones",
        ]
        start_row = 3
        for col, header in enumerate(headers):
            worksheet.write(start_row, col, header, formats["header"])

        current_row = start_row + 1
        totals = {
            "cash": 0.0,
            "checks": 0.0,
            "card": 0.0,
            "invoices": 0.0,
            "transfers": 0.0,
            "expenses": 0.0,
            "total_collected": 0.0,
            "difference": 0.0,
        }
        for row in session_rows:
            worksheet.write(current_row, 0, row["cashbox"], formats["text"])
            worksheet.write_number(current_row, 1, row["cash"], formats["money"])
            worksheet.write_number(current_row, 2, row["checks"], formats["money"])
            worksheet.write_number(current_row, 3, row["card"], formats["money"])
            worksheet.write_number(current_row, 4, row["invoices"], formats["money"])
            worksheet.write_number(current_row, 5, row["transfers"], formats["money"])
            worksheet.write_number(current_row, 6, row["expenses"], formats["money"])
            worksheet.write_number(current_row, 7, row["total_collected"], formats["money"])
            worksheet.write_number(current_row, 8, row["difference"], formats["money"])
            worksheet.write(current_row, 9, row["observations"], formats["text"])
            for key in totals:
                totals[key] += row[key]
            current_row += 1

        worksheet.write(current_row, 0, "Totales", formats["total_label"])
        worksheet.write_number(current_row, 1, totals["cash"], formats["total_money"])
        worksheet.write_number(current_row, 2, totals["checks"], formats["total_money"])
        worksheet.write_number(current_row, 3, totals["card"], formats["total_money"])
        worksheet.write_number(current_row, 4, totals["invoices"], formats["total_money"])
        worksheet.write_number(current_row, 5, totals["transfers"], formats["total_money"])
        worksheet.write_number(current_row, 6, totals["expenses"], formats["total_money"])
        worksheet.write_number(current_row, 7, totals["total_collected"], formats["total_money"])
        worksheet.write_number(current_row, 8, totals["difference"], formats["total_money"])
        worksheet.write(current_row, 9, "", formats["total_label"])

    def _write_bank_breakdown_block(self, worksheet, formats, breakdown_rows, transfer_rows, cheque_rows):
        left_row = 14
        worksheet.merge_range(left_row, 0, left_row, 2, "Desglose de valores enviados a banco", formats["section"])
        worksheet.write(left_row + 1, 0, "Denominación", formats["header"])
        worksheet.write(left_row + 1, 1, "Cantidad", formats["header"])
        worksheet.write(left_row + 1, 2, "Total", formats["header"])

        current_left = left_row + 2
        total_cash = 0.0
        for row in breakdown_rows:
            worksheet.write(current_left, 0, row["label"], formats["text"])
            worksheet.write_number(current_left, 1, row["quantity"], formats["text_center"])
            worksheet.write_number(current_left, 2, row["total"], formats["money"])
            total_cash += row["total"]
            current_left += 1

        worksheet.write(current_left, 0, "Cheques", formats["section"])
        worksheet.write(current_left, 1, "", formats["section"])
        worksheet.write(current_left, 2, "", formats["section"])
        current_left += 1

        total_checks = 0.0
        if cheque_rows:
            for index, cheque in enumerate(cheque_rows, start=1):
                worksheet.write(current_left, 0, cheque["label"] or f"Cheque #{index}", formats["text"])
                worksheet.write(current_left, 1, "", formats["text"])
                worksheet.write_number(current_left, 2, cheque["amount"], formats["money"])
                total_checks += cheque["amount"]
                current_left += 1
        else:
            worksheet.write(current_left, 0, "Sin cheques", formats["text"])
            worksheet.write(current_left, 1, "", formats["text"])
            worksheet.write_number(current_left, 2, 0.0, formats["money"])
            current_left += 1

        worksheet.write(current_left, 0, "Total efectivo:", formats["total_label"])
        worksheet.write_number(current_left, 1, total_cash, formats["total_money"])
        worksheet.write(current_left, 2, "", formats["total_label"])
        current_left += 1
        worksheet.write(current_left, 0, "Total cheques:", formats["total_label"])
        worksheet.write_number(current_left, 1, total_checks, formats["total_money"])
        worksheet.write(current_left, 2, "", formats["total_label"])
        current_left += 1
        worksheet.write(current_left, 0, "Total general:", formats["total_label"])
        worksheet.write_number(current_left, 1, total_cash + total_checks, formats["total_money"])
        worksheet.write(current_left, 2, "", formats["total_label"])

        right_row = 15
        worksheet.merge_range(right_row, 5, right_row, 7, "Detalle movimientos: TF / datáfono", formats["section"])
        worksheet.write(right_row + 1, 5, "Caja", formats["header"])
        worksheet.write(right_row + 1, 6, "Documento", formats["header"])
        worksheet.write(right_row + 1, 7, "Monto", formats["header"])

        current_right = right_row + 2
        if transfer_rows:
            for row in transfer_rows:
                worksheet.write(current_right, 5, row["cashbox"], formats["text"])
                worksheet.write(current_right, 6, row["document"], formats["text"])
                worksheet.write_number(current_right, 7, row["amount"], formats["money"])
                current_right += 1
        else:
            worksheet.write(current_right, 5, "Sin movimientos", formats["text"])
            worksheet.write(current_right, 6, "", formats["text"])
            worksheet.write_number(current_right, 7, 0.0, formats["money"])
            current_right += 1

        return max(current_left, current_right)
