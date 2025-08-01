# -*- coding: utf-8 -*-
###################################################################################
#    A part of Contigo Project <https://www.manexware.com>
#
#    Manexware S.A.
#    Copyright (C) 2018-TODAY Manexware S.A. (<https://www.manexware.com>).
#    Author: Manuel Vega (<https://www.manexware.com>)
#
#    This program is free software: you can modify
#    it under the terms of the GNU Affero General Public License (AGPL) as
#    published by the Free Software Foundation, either version 3 of the
#    License, or (at your option) any later version.
#
#    This program is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU Affero General Public License for more details.
#
#    You should have received a copy of the GNU Affero General Public License
#    along with this program.  If not, see <https://www.gnu.org/licenses/>.
#
#    noinspection PyStatementEffect
###################################################################################
{
    'name': "Contabilidad Costa Rica",
    'summary': '',
    'author': "Manexware S.A",
    'website': "https://www.manexware.com",
    'category': 'Account',
    "version": "17.0.1.0.0",
    'license': 'LGPL-3',

    # any module necessary for this one to work correctly
    'depends': ['cr_electronic_invoice', 'account_usability'],

    # always loaded
    'data': [
        # 'security/ir.model.access.csv',
        'security/account_security.xml',
        'views/menu_views.xml'

    ],
    'installable': True,
    'application': True,
}
