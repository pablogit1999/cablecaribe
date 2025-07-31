# -*- coding: utf-8 -*-
import datetime
from odoo import models, fields, api, _
from stdnum.ec import ruc, ci
import tempfile
import binascii
import xlrd
from odoo.exceptions import ValidationError


class WizardImportMove(models.TransientModel):
    _name = 'wizard.import.move'
    _description = 'Asistente para importar asientos contables'

    file_select = fields.Binary(string="Excel", required=True)

    def convert_excel_date(self, excel_date):
        # Excel considera el 30 de diciembre de 1899 como el día 0
        start_date = datetime.datetime(1899, 12, 30)
        return start_date + datetime.timedelta(days=excel_date)

    def import_file(self):
        try:
            fp = tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx")
            fp.write(binascii.a2b_base64(self.file_select))
            fp.seek(0)
            workbook = xlrd.open_workbook(fp.name)
            sheet = workbook.sheet_by_index(0)
        except Exception as error:
            raise ValidationError(_('No hay ningún archivo excel que procesar!'))

        account = self.env['account.account']
        journal = self.env['account.journal']
        move = self.env['account.move']
        partner = self.env['res.partner']
        header, lines = {'journal_id': None, 'ref': None, 'date': None, 'line_ids': None}, []
        error = []
        partners_not_found = []
        for row_no in range(sheet.nrows):
            line = list(
                map(lambda row: isinstance(row.value, bytes) and row.value.encode('utf-8') or str(row.value),
                    sheet.row(row_no)))
            if row_no == 1:
                if not journal.search([('code', '=', line[0])]):
                    raise ValidationError(_('No existe el diario'))
                if not line[2]:
                    raise ValidationError(_('Ingrese una fecha'))

                header['journal_id'] = journal.search([('code', '=', line[0])]).id
                header['ref'] = line[1]
                header['date'] = datetime.datetime.strptime(line[2], '%d/%m/%Y')
                header['move_type'] = 'entry'
            if row_no > 2:
                # code_account = line[0].split('.')
                if not account.search([('code', '=', line[0])]):
                    error.append(line[0])
                if line[1]:
                    partner_id = partner.search([('vat', '=', line[1]), ('parent_id', '=', False)])
                    if len(partner_id) > 1:
                        raise ValidationError(_('Contacto Repetido {}'.format(line[1])))
                    if not partner_id:
                        partners_not_found.append(line[1])
                        # raise ValidationError(_('No existe el Contacto {}'.format(line[1])))
                date_excel = sheet.cell_value(row_no, 6)
                date_maturity = False
                if date_excel != '':
                    if isinstance(date_excel, (int, float)):
                        # date = self.convert_excel_date(date_excel)
                        date_maturity = self.convert_excel_date(date_excel)
                    else:
                        date_maturity = datetime.datetime.strptime(date_excel, '%d/%m/%Y')
                lines.append((0, 0, {
                    'account_id': account.search([('code', '=', line[0])]).id,
                    'partner_id': (partner_id.id if line[1] else ''),
                    'name': line[3] or '',
                    'debit': float(line[4] or 0.0),
                    'credit': float(line[5] or 0.0),
                    'date_maturity': date_maturity or False,
                }))

        header['line_ids'] = lines
        if error:
            error = set(error)
            str_error = ' / '.join(error)
            raise ValidationError(_('No existe las siguientes cuentas contables: ' + str_error))

        if partners_not_found:
            raise ValidationError("Contactos no encontrados {}".format(partners_not_found))

        move_create = move.create(header)
        move_create.action_post()

        res_id = move_create

        ctx = self._context.copy()
        ctx['default_move_type'] = 'entry'
        ctx['view_no_maturity'] = True
        form_view_id = self.env.ref("account.view_move_form").id

        return {
            'name': _('Asiento Contable'),
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'view_mode': 'form',
            'res_id': res_id.id,
            'views': [(form_view_id, 'form')],
            'context': ctx,
            'target': 'current',
        }
