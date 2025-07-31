# -*- coding: utf-8 -*-
from odoo import fields, models, api
import io
import base64


class ReportSalesVsCostsXlsx(models.AbstractModel):
    _name = 'report.sale_stock_cr.report_sales_vs_costs_xlsx'
    _inherit = 'report.report_xlsx.abstract'
    _description = 'Reporte de Ventas vs Costos'

    def generate_xlsx_report(self, workbook, data, obj):
        sheet = workbook.add_worksheet()
        format_title = workbook.add_format({'font_size': 16, 'align': 'center', 'text_wrap': True})
        format_text = workbook.add_format({'font_size': 12, 'align': 'left', 'text_wrap': True, 'left': True,
                                           'top': True, 'right': True, 'bottom': True})
        format_money = workbook.add_format({'font_size': 12, 'align': 'right', 'left': True, 'top': True, 'right': True,
                                            'bottom': True, 'text_wrap': True, 'num_format': '#,##0.00'})
        format_date = workbook.add_format({'num_format': 'dd-mm-yyyy', 'font_size': 12, 'align': 'right',
                                           'right': True, 'left': True, 'bottom': True, 'top': True})
        format_table_header = workbook.add_format({'font_size': 12, 'align': 'center', 'text_wrap': True, 'bg_color': '#E7E7E7',
                                                   'left': True, 'top': True, 'right': True, 'bottom': True})

        column_sizes = (12, 20, 40, 20, 20, 40, 10, 20, 20, 10, 10, 10, 11, 10, 10)
        for i, column_size in enumerate(column_sizes):
            sheet.set_column(i + 1, i + 1, column_size)

        result = obj.get_data()

        sheet.merge_range('B1:O1', 'VENTAS vs COSTOS GENERALES POR TRANSACCIÓN', format_title)

        sheet.write(1, 1, 'Fecha', format_table_header)
        sheet.write(1, 2, 'N° Documento', format_table_header)
        sheet.write(1, 3, 'Cliente', format_table_header)
        sheet.write(1, 4, 'Código', format_table_header)
        sheet.write(1, 5, 'Serial', format_table_header)
        sheet.write(1, 6, 'Descripción', format_table_header)
        sheet.write(1, 7, 'Cantidad', format_table_header)
        sheet.write(1, 8, 'Costo Unitario', format_table_header)
        sheet.write(1, 9, 'Precio Unitario', format_table_header)
        sheet.write(1, 10, 'Descuento %', format_table_header)
        sheet.write(1, 11, 'Venta Neta', format_table_header)
        sheet.write(1, 12, 'Utilidad / Perdida', format_table_header)

        row = 2
        for d in result:
            sheet.write(row, 1, d['date'], format_date)
            sheet.write(row, 2, d['order_name'], format_text)
            sheet.write(row, 3, d['partner_id'].name, format_text)
            sheet.write(row, 4, d['code'], format_text)
            sheet.write(row, 5, d['serial'], format_text)
            sheet.write(row, 6, d['description'], format_text)
            sheet.write(row, 7, d['quantity'], format_text)
            sheet.write(row, 8, d['cost'], format_money)
            sheet.write(row, 9, d['price'], format_money)
            sheet.write(row, 10, d['discount'], format_money)
            sheet.write(row, 11, d['amount'], format_money)
            sheet.write(row, 12, d['amount'] - d['cost'], format_money)
            row += 1
