{
    "name": "Pagos Personalizados",
    'summary': 'Módulo para gestionar pagos personalizados',
    'description': """
        Permitir gestionar pagos personalizados, ofreciendo funcionalidades 
        para adaptar los métodos y procesos de pago a las necesidades específicas de los 
        clientes o empresas. Incluye opciones para métodos de pago alternativos, términos 
        de pago flexibles, configuración de facturación personalizada y automatización de 
        procesos de pago.
    """,
    'author': 'Manexware S.A.',
    'company': 'Manexware S.A.',
    'website': 'https://www.manexware.com',
    "version": "17.0.0.0.0",
    "category": "Accounting/Accounting",
    "license": "OPL-1",
    "price": "19.99",
    "currency": "USD",
    "support": 'soporte@manexware.com',
    "maintainers": [""],
    "depends": ["account"],
    "data": [
        'security/ir.model.access.csv',
        'views/account_payment_view.xml',
    ],
    "images": ["static/description/cover.gif"],
    "installable": True,
    "application": False,
}
