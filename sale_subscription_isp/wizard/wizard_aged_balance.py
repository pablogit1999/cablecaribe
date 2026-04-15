# Copyright 2025 Manexware S.A.
# License AGPL-3.0 or later

import base64
import io
from datetime import date

from odoo import fields, models
from odoo.exceptions import UserError

try:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter
except ImportError:
    raise UserError("Debe instalar openpyxl para exportar Excel")


class WizardAgedBalance(models.TransientModel):
    _name = "wizard.aged.balance"
    _description = "Antiguedad de saldos"

    year = fields.Integer(
        string="Ano",
        required=True,
        default=lambda self: fields.Date.context_today(self).year,
    )
    file_name = fields.Char()
    file_data = fields.Binary(string="Archivo Excel")

    def _get_date_at(self):
        self.ensure_one()
        if not self.year or self.year < 2000:
            raise UserError("Debe indicar un ano valido para generar el reporte.")
        year_end = date(self.year, 12, 31)
        today = fields.Date.context_today(self)
        return min(year_end, today)

    def _get_installment_type(self, installment):
        name = installment.name or ""
        if installment.is_overdue_fee or name.startswith("3"):
            return "Mora"
        if name.startswith("2"):
            return "Planes"
        return "Otros"

    def _get_month_key(self, installment):
        period_date = installment.start or installment.due
        if not period_date:
            return "anterior"
        if period_date.year < self.year:
            return "anterior"
        if period_date.year > self.year:
            return None
        return f"month_{period_date.month:02d}"

    def _get_month_headers(self):
        month_labels = [
            "Enero",
            "Febrero",
            "Marzo",
            "Abril",
            "Mayo",
            "Junio",
            "Julio",
            "Agosto",
            "Septiembre",
            "Octubre",
            "Noviembre",
            "Diciembre",
        ]
        return [f"{label} {self.year}" for label in month_labels]

    def _get_sector(self, contract):
        return (
            contract.zone_id.name
            or contract.county_id.name
            or contract.district_id.name
            or ""
        )

    def _get_service_status(self, contract):
        active_states = {"3_progress", "14_courtesy", "9_to_install", "10_to_reinstall"}
        service_state = "ACTIVO" if contract.subscription_state in active_states else "INACTIVO"
        parts = []
        if contract.plan_type in ("simple", "duo"):
            parts.append(f"Internet:{service_state}")
        if contract.plan_type in ("tv", "duo"):
            parts.append(f"CATV:{service_state}")
        return " ".join(parts)

    def _format_date(self, value):
        return value.strftime("%d/%m/%Y") if value else ""

    def _set_worksheet_layout(self, ws, widths, freeze_cell="A2"):
        header_fill = PatternFill(fill_type="solid", fgColor="D9EAF7")
        header_font = Font(bold=True)
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font
        for idx, width in enumerate(widths, start=1):
            ws.column_dimensions[get_column_letter(idx)].width = width
        ws.freeze_panes = freeze_cell

    def action_generate_excel(self):
        self.ensure_one()
        date_at = self._get_date_at()

        installments = self.env["subscription.installment"].search(
            [
                ("subscription_id", "!=", False),
                ("state", "in", ("pending", "mora")),
                ("balance", ">", 0),
                ("start", "<=", date_at),
                ("subscription_id.company_id", "=", self.env.company.id),
            ],
            order="contract_number, due, start, name",
        )

        if not installments:
            raise UserError("No existen saldos abiertos para el ano seleccionado.")

        contract_rows = {}
        contract_state_labels = dict(self.env["sale.order"]._fields["subscription_state"].selection)

        for installment in installments:
            contract = installment.subscription_id
            contract_state_label = contract_state_labels.get(contract.subscription_state, "")
            month_key = self._get_month_key(installment)
            installment_type = self._get_installment_type(installment)
            balance = round(installment.balance, 2)

            if not month_key:
                continue

            data = contract_rows.setdefault(
                contract.id,
                {
                    "row_number": 0,
                    "contract_number": contract.contract_number,
                    "customer": contract.partner_id.name,
                    "contract_state": contract_state_label,
                    "type_contract": dict(contract._fields["type_contract"].selection).get(contract.type_contract, ""),
                    "sector": self._get_sector(contract),
                    "service_status": self._get_service_status(contract),
                    "contract_date": contract.contract_date,
                    "cut_date": contract.cut_date,
                    "open_installments": 0,
                    "oldest_due": installment.due,
                    "anterior": 0.0,
                    "month_01": 0.0,
                    "month_02": 0.0,
                    "month_03": 0.0,
                    "month_04": 0.0,
                    "month_05": 0.0,
                    "month_06": 0.0,
                    "month_07": 0.0,
                    "month_08": 0.0,
                    "month_09": 0.0,
                    "month_10": 0.0,
                    "month_11": 0.0,
                    "month_12": 0.0,
                    "planes": 0.0,
                    "mora": 0.0,
                    "otros": 0.0,
                    "total": 0.0,
                },
            )

            data["open_installments"] += 1
            data[month_key] += balance
            data["total"] += balance

            if installment_type == "Planes":
                data["planes"] += balance
            elif installment_type == "Mora":
                data["mora"] += balance
            else:
                data["otros"] += balance

            if installment.due and installment.due < data["oldest_due"]:
                data["oldest_due"] = installment.due

        wb = Workbook()
        ws = wb.active
        ws.title = "Antiguedad saldos"
        month_headers = self._get_month_headers()
        ws.append(
            [
                "No",
                "Codigo",
                "Estado",
                "Cliente",
                "Tipo",
                "Sector",
                "Estado Servicios",
                "Fecha Instalacion",
                    "Fecha Ultimo Corte",
                    "Anterior",
                *month_headers,
                "Saldo total",
            ]
        )

        money_columns = set(range(10, 24))
        for index, row in enumerate(
            sorted(contract_rows.values(), key=lambda item: (item["customer"], item["contract_number"])),
            start=1,
        ):
            row["row_number"] = index
            ws.append(
                [
                    row["row_number"],
                    row["contract_number"],
                    row["contract_state"],
                    row["customer"],
                    row["type_contract"],
                    row["sector"],
                    row["service_status"],
                    self._format_date(row["contract_date"]),
                    self._format_date(row["cut_date"]),
                    round(row["anterior"], 2),
                    round(row["month_01"], 2),
                    round(row["month_02"], 2),
                    round(row["month_03"], 2),
                    round(row["month_04"], 2),
                    round(row["month_05"], 2),
                    round(row["month_06"], 2),
                    round(row["month_07"], 2),
                    round(row["month_08"], 2),
                    round(row["month_09"], 2),
                    round(row["month_10"], 2),
                    round(row["month_11"], 2),
                    round(row["month_12"], 2),
                    round(row["total"], 2),
                ]
            )

        for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
            for idx in money_columns:
                row[idx - 1].number_format = '#,##0.00'
        self._set_worksheet_layout(
            ws,
            [8, 16, 18, 30, 14, 18, 24, 18, 18, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 16],
        )

        buffer = io.BytesIO()
        wb.save(buffer)
        buffer.seek(0)

        self.file_name = f"antiguedad_saldos_{self.year}.xlsx"
        self.file_data = base64.b64encode(buffer.read())

        return {
            "type": "ir.actions.act_url",
            "url": f"/web/content/{self._name}/{self.id}/file_data/{self.file_name}?download=true",
            "target": "self",
        }
