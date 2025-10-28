{
    'name': 'Proveedores',
    "version": "17.0.1.0.0",
    'depends': ['base', 'mail', 'cr_electronic_invoice'],
    'author': 'Julio CRR, FacturaOdooCR.com',
    'category': 'Tools',
    'license':'LGPL-3',
    'summary': "Importación de facturas de proveedores",
    'description': "Importe desde el correo electrónico por POP o IMAP las facturas electrónicas de sus proveedores",
    'data': [
        #'views/email_scan_view.xml',
        'security/security_rule.xml',
        'views/cr_electronic_invoice_emails_views.xml',
        'views/cr_electronic_invoice_servers_views.xml',
        'security/cr_electronic_invoice_emails_security.xml',
        'security/ir.model.access.csv',
        'data/ir_cron_data.xml'
    ],
    'installable': True,
    'application': True,
}
