from odoo import models
ROW_HEIGHT = 18


class ReconciliationMovesXlsx(models.AbstractModel):
    _name = 'report.bank_reconciliation.reconciliation_moves_xlsx'
    _inherit = 'report.report_xlsx.abstract'
    _description = 'Movimientos de reconciliación'

    def generate_xlsx_report(self, workbook, data, obj):
        company = self.env.company

        sheet = workbook.add_worksheet()

        format_title = workbook.add_format({'font_size': 10, 'bottom': False, 'right': False, 'left': False,
                                            'top': False, 'align': 'center', 'bold': True})

        format_user_bold = workbook.add_format({'font_size': 10, 'bottom': False, 'right': False, 'left': False,
                                                'top': False, 'align': 'center', 'bold': True})

        format_right = workbook.add_format({'font_size': 10, 'bottom': False, 'right': False, 'left': False,
                                            'top': False, 'align': 'right', 'bold': False})

        format_date = workbook.add_format(
            {'num_format': 'dd/mm/yy', 'font_size': 12, 'align': 'right', 'right': False, 'left': False,
             'bottom': False, 'top': False, 'bold': False, })

        format_money = workbook.add_format(
            {'num_format': '#,##0.00', 'font_size': 8, 'align': 'right', 'right': False, 'left': False,
             'bottom': False, 'top': False, 'bold': False, 'text_wrap': True, })

        format_header = workbook.add_format({'font_size': 10, 'bottom': True, 'right': True, 'left': True,
                                             'top': True, 'align': 'center', 'bold': True, 'bg_color': '#d5d5d5'})

        format_body = workbook.add_format({'font_size': 8, 'align': 'center', 'right': False, 'left': False,
                                           'bottom': False, 'top': False, 'text_wrap': True, })
        format_body_left = workbook.add_format({'font_size': 8, 'align': 'left', 'right': False, 'left': False,
                                                'bottom': False, 'top': False, 'text_wrap': True, })
        format_date = workbook.add_format(
            {'num_format': 'dd/mm/yy', 'font_size': 8, 'align': 'center', 'right': False, 'left': False,
             'bottom': False, 'top': False, 'bold': False, 'text_wrap': True, })

        sheet.set_landscape()  # Orientación de la Hoja
        reconciliation = obj

        # ancho de columnas
        COLUM_SIZES = [12, 16, 20, 20, 20, 12, 12, 15, 25]
        for position in range(len(COLUM_SIZES)):
            sheet.set_column(position, position, COLUM_SIZES[position])

        period = u'Del %s al %s' % (reconciliation.start_date, reconciliation.end_date)
        index = 6
        sheet.write(2, 3, company.name, format_title)
        sheet.write(3, 3, 'MOVIMIENTOS DE LA CONCILIACIÓN', format_title)
        sheet.write(4, 3, period, format_title)

        sheet.write(index, 0, 'FECHA', format_header)
        sheet.write(index, 1, 'NRO MOV ASIENTO', format_header)
        sheet.write(index, 2, 'EMPRESA', format_header)
        sheet.write(index, 3, 'TIPO MOV', format_header)
        sheet.write(index, 4, '# CHEQUE', format_header)
        sheet.write(index, 5, 'DEBE', format_header)
        sheet.write(index, 6, 'HABER', format_header)
        sheet.write(index, 7, 'CONCEPTO', format_header)
        sheet.write(index, 8, 'BANCO', format_header)

        row = index + 1
        for line in reconciliation.account_move_line_ids:
            if line.is_account_reconcile:
                sheet.write(row, 0, line.date.strftime("%d/%m/%Y"), format_body)
                sheet.write(row, 1, line.move_id.name or '', format_body_left)
                sheet.write(row, 2, line.partner_id.name or '', format_body_left)
                sheet.write(row, 3, line.name or '', format_body_left)
                sheet.write(row, 4, line.move_id.payment_id.check_id.number or '-', format_body_left)
                sheet.write(row, 5, line.debit or '0.00', format_money)
                sheet.write(row, 6, line.credit or '-', format_money)
                sheet.write(row, 7, line.ref or '', format_body_left)
                sheet.write(row, 8, line.move_id.journal_id.bank_id.name or '', format_body_left)
                row += 1
