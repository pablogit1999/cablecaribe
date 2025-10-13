{
    'name': "Field JSON",
    'summary': "Field JSON",
    'author': 'Hoang Minh Hieu',
    'version': '17.0.1.0.0',
    'license': 'LGPL-3',
    'support ': 'hieuhoangminh1996@gmail.com',
    'depends': ['web'],
    'data': [
    ],
    'assets': {
        'web.assets_backend': [
            'web_field_json/static/lib/json-viewer-master/src/json-viewer.css',
            'web_field_json/static/lib/json-viewer-master/src/json-viewer.js',

            'web_field_json/static/src/json/json.scss',
            'web_field_json/static/src/json/json.xml',
            'web_field_json/static/src/json/json.js',
        ],
    },
    'images': ['static/description/main_screenshot.png'],
    'installable': True,
    'application': False,
}
