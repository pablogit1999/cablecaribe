from odoo import models, api

class TicketCajaReport(models.AbstractModel):
    _name = "report.manex_ticket_caja_dict.report_ticket_caja_document"
    _description = "Reporte de Ticket de Caja (Dict)"

    @api.model
    def _get_report_values(self, docids, data=None):
        if not data or 'values' not in data:
            raise ValueError("Debe proporcionar un diccionario 'values' con los datos del ticket.")
        return {'data': data}
