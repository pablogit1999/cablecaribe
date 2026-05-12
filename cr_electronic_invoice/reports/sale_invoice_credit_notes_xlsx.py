# -*- coding: utf-8 -*-
from odoo import models


class SaleInvoiceCreditNotesReportXlsx(models.AbstractModel):
    _name = "report.cr_electronic_invoice.report_sale_invoice_credit_notes"
    _inherit = 'report.report_xlsx.abstract'
    _description = 'Reporte de facturas de venta y notas de crédito'

    def generate_xlsx_report(self, workbook, data, obj):
        sheet = workbook.add_worksheet()

        data = obj.generate_data()
        lines = data['lines']

        # Formatos
        format_date = workbook.add_format({'num_format': 'dd-mm-yyyy', 'font_size': 12, 'align': 'right'})
        format_text = workbook.add_format({'font_size': 12, 'align': 'right'})
        format_text_name = workbook.add_format({'font_size': 12, 'align': 'left'})
        format_number = workbook.add_format({'font_size': 12, 'align': 'right', 'num_format': '#,##0.00'})
        format_total_label = workbook.add_format({'font_size': 12, 'bold': True, 'align': 'right'})
        format_title_header = workbook.add_format({'font_size': 12, 'align': 'left', 'bottom': True})
        format_total_number = workbook.add_format({
            'font_size': 12,
            'align': 'right',
            'num_format': '#,##0.00',
            'bold': True,
        })
        format_percent = workbook.add_format({
            'font_size': 12,
            'align': 'right',
            'num_format': '0.00%',  # se mostrará como 0.75%
        })
        format_warning_row = workbook.add_format({'bg_color': '#FFF2CC'})

        column_sizes = (18, 27, 25, 18, 16, 20, 10, 15, 15, 40, 10, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15)
        for i, column_size in enumerate(column_sizes):
            sheet.set_column(i, i, column_size)

        # Títulos
        sheet.merge_range('A1:B1', u'REPORTE GENERAL DE FACTURACIÓN')
        sheet.merge_range('A2:B2', u'EMPRESA: %s' % self.env.company.name)
        sheet.write('O2', 0.0075, format_percent)  # 0.75%
        sheet.write('P2', 0.01, format_percent)  # 1%

        lines_row_header = 2
        header_row = 2

        # Encabezados
        sheet.write(lines_row_header, 0, 'Tipo Comprobante', format_title_header)
        sheet.write(lines_row_header, 1, 'N° Comprobante', format_title_header)
        sheet.write(lines_row_header, 2, 'N° Comprobante Afecta', format_title_header)
        sheet.write(lines_row_header, 3, 'Estado de factura', format_title_header)
        sheet.write(lines_row_header, 4, 'Estado FE', format_title_header)
        sheet.write(lines_row_header, 5, 'Respuesta de Hacienda', format_title_header)
        sheet.write(lines_row_header, 6, 'Fecha', format_title_header)
        sheet.write(lines_row_header, 7, 'Cédula identificación', format_title_header)
        sheet.write(lines_row_header, 8, 'Contrato', format_title_header)
        sheet.write(lines_row_header, 9, 'Nombre', format_title_header)
        sheet.write(lines_row_header, 10, 'Sucursal', format_title_header)
        sheet.write(lines_row_header, 11, 'Tarifa TV', format_title_header)
        sheet.write(lines_row_header, 12, 'Tarifa Internet', format_title_header)
        sheet.write(lines_row_header, 13, 'Instalación / Traslado', format_title_header)
        sheet.write(lines_row_header, 14, '911', format_title_header)
        sheet.write(lines_row_header, 15, 'Cruz Roja', format_title_header)
        sheet.write(lines_row_header, 16, 'Mora', format_title_header)
        sheet.write(lines_row_header, 17, 'Soporte y Mantenimiento', format_title_header)
        sheet.write(lines_row_header, 18, 'Otros', format_title_header)
        sheet.write(lines_row_header, 19, 'Total Grabado', format_title_header)
        sheet.write(lines_row_header, 20, 'Total Exento', format_title_header)
        sheet.write(lines_row_header, 21, 'Total Exonerado', format_title_header)
        sheet.write(lines_row_header, 22, 'IVA', format_title_header)
        sheet.write(lines_row_header, 23, 'Total con iva', format_title_header)
        sheet.write(lines_row_header, 24, 'Total ingresos', format_title_header)

        # ===== Acumuladores para totales por columna =====
        sum_col11 = sum_col12 = sum_col13 = 0.0
        sum_col14 = sum_col15 = sum_col16 = 0.0
        sum_col17 = sum_col18 = sum_col19 =0.0
        sum_col20 = sum_col21 = sum_col22 = sum_col23 =  sum_col24 = 0.0

        row = header_row + 1
        for line in lines:
            sheet.write(row, 0, line.get('tipo_documento') or '', format_text)
            sheet.write(row, 1, line.get('sequence') or '', format_text)
            sheet.write(row, 2, line.get('invoice_reference') or '', format_text)
            sheet.write(row, 3, line.get('invoice_status') or '', format_text)
            sheet.write(row, 4, line.get('invoice_fe') or '', format_text)
            sheet.write(row, 5, line.get('electronic_invoice_return_message') or '', format_text)

            if line.get('invoice_date'):
                sheet.write(row, 6, line['invoice_date'], format_date)

            sheet.write(row, 7, line.get('vat') or '', format_text)
            sheet.write(row, 8, line.get('contract_name') or '', format_text)
            sheet.write(row, 9, line.get('partner_name') or '', format_text_name)
            sheet.write(row, 10, line.get('state') or '', format_text)

            val_col11 = float(line.get('consu_price_unit', 0.0))
            col11 = -val_col11 if line.get('tipo_documento') == 'Nota de Crédito' else val_col11# Tarifa TV
            val_col12 = float(line.get('price_internet', 0.0))
            col12 = -val_col12 if line.get('tipo_documento') == 'Nota de Crédito' else val_col12  # Tarifa Internet
            val_col13 = float(line.get('price_subscription', 0.0))
            col13 = -val_col13 if line.get('tipo_documento') == 'Nota de Crédito' else val_col13  # Instalación / Traslado
            val_col14 = float(line.get('price_911', 0.0))
            col14 = -val_col14 if line.get('tipo_documento') == 'Nota de Crédito' else val_col14  # 911
            val_col15 = float(line.get('price_cruz_roja', 0.0))
            col15 = -val_col15 if line.get('tipo_documento') == 'Nota de Crédito' else val_col15  # Cruz Roja
            val_col16 = float(line.get('price_mora', 0.0))
            col16 = -val_col16 if line.get('tipo_documento') == 'Nota de Crédito' else val_col16  # Mora
            val_col17 = float(line.get('price_soporte', 0.0))
            col17 = -val_col17 if line.get('tipo_documento') == 'Nota de Crédito' else val_col17  # Soporte y Mant.
            val_col18 = float(line.get('others_amount', 0.0))
            col18 = -val_col18 if line.get('tipo_documento') == 'Nota de Crédito' else val_col18  # Otros
            val_col19 = float(line.get('iva_13_base', 0.0))
            col19 = -val_col19 if line.get('tipo_documento') == 'Nota de Crédito' else val_col19  # Otros
            val_col20 = float(line.get('iva_0', 0.0))
            col20 = -val_col20 if line.get('tipo_documento') == 'Nota de Crédito' else val_col20  # IVA 0% (base exenta)
            val_col21 = float(line.get('iva_0_exonerado', 0.0))
            col21 = -val_col21 if line.get('tipo_documento') == 'Nota de Crédito' else val_col21
            val_col22 = float(line.get('iva_13', 0.0))
            col22 = -val_col22 if line.get('tipo_documento') == 'Nota de Crédito' else val_col22  # TOTAL
            val_col23 = float(line.get('invoice_total', 0.0))
            col23 = -val_col23 if line.get('tipo_documento') == 'Nota de Crédito' else val_col23  # TOTAL



            sheet.write(row, 11, col11, format_number)
            sheet.write(row, 12, col12, format_number)
            sheet.write(row, 13, col13, format_number)
            sheet.write(row, 14, col14, format_number)
            sheet.write(row, 15, col15, format_number)
            sheet.write(row, 16, col16, format_number)
            sheet.write(row, 17, col17, format_number)
            sheet.write(row, 18, col18, format_number)

            # total_grabado = col11 + col12 + col13 + col14 + col15 + col16 + col17 + col18
            total_grabado = col19
            total_exento = col14 + col15 + col20
            total_exonerado = col21  # columna 21 separada
            sheet.write(row, 19, col19, format_number)
            # sheet.write(row, 20, col20, format_number)
            sheet.write(row, 20, total_exento, format_number)
            sheet.write(row, 21, total_exonerado, format_number)
            sheet.write(row, 22, col22, format_number)

            # total = total_grabado + total_exento + col22
            total = col23
            sheet.write(row, 23, total, format_number)
            sheet.write(row, 24, total_grabado + total_exonerado,format_number)

            # ===== Acumular totales por columna =====
            sum_col11 += col11
            sum_col12 += col12
            sum_col13 += col13
            sum_col14 += col14
            sum_col15 += col15
            sum_col16 += col16
            sum_col17 += col17
            sum_col18 += col18
            sum_col19 += total_grabado
            sum_col20 += total_exento
            sum_col21 += total_exonerado
            sum_col22 += col22
            sum_col23 += total
            sum_col24 += total_grabado + total_exonerado

            row += 1

        if lines:
            first_data_row = header_row + 1
            last_data_row = row - 1
            first_data_excel_row = first_data_row + 1
            sheet.conditional_format(first_data_row, 0, last_data_row, 24, {
                'type': 'formula',
                'criteria': (
                    f'=OR('
                    f'ROUND($M{first_data_excel_row}*$O$2,2)<>ROUND($O{first_data_excel_row},2),'
                    f'ROUND($M{first_data_excel_row}*$P$2,2)<>ROUND($P{first_data_excel_row},2)'
                    f')'
                ),
                'format': format_warning_row,
            })

        # ===== Fila de TOTALES =====
        total_row = row  # primera fila libre después de los datos

        # Totales por columna
        sheet.write(total_row, 11, sum_col11, format_total_number)
        sheet.write(total_row, 12, sum_col12, format_total_number)
        sheet.write(total_row, 13, sum_col13, format_total_number)
        sheet.write(total_row, 14, sum_col14, format_total_number)
        sheet.write(total_row, 15, sum_col15, format_total_number)
        sheet.write(total_row, 16, sum_col16, format_total_number)
        sheet.write(total_row, 17, sum_col17, format_total_number)
        sheet.write(total_row, 18, sum_col18, format_total_number)
        sheet.write(total_row, 19, sum_col19, format_total_number)
        sheet.write(total_row, 20, sum_col20, format_total_number)
        sheet.write(total_row, 21, sum_col21, format_total_number)
        sheet.write(total_row, 22, sum_col22, format_total_number)
        sheet.write(total_row, 23, sum_col23, format_total_number)
        sheet.write(total_row, 24, sum_col24, format_total_number)

        # ===== Fila extra: (Total Internet col 9) * L2 =====
        extra_row = total_row + 1

        # Fila Excel
        excel_total_row = total_row + 1

        # Celda de total Internet
        internet_total_cell = f"J{excel_total_row}"

        # Fórmula que referencia J{fila_totales} y L2 y M2
        formula = f"={internet_total_cell}*$O$2"
        formula_1 = f"={internet_total_cell}*$P$2"

        # Valor precalculado en Python
        result_075 = sum_col12 * 0.0075
        result_1 = sum_col12 * 0.01

        # Escribir fórmula en col 11 (L) con valor precalculado
        sheet.write_formula(extra_row, 14, formula, format_total_number, result_075)

        # Escribir fórmula en col 12 (M) con valor precalculado
        sheet.write_formula(extra_row, 15, formula_1, format_total_number, result_1)

