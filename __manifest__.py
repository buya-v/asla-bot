{
    'name': 'AslaBot - Support Ticket Bot',
    'version': '16.0.1.0.0',
    'category': 'Discuss',
    'summary': 'Collects support tickets for autoschool customization via Discussion',
    'description': 'AslaBot appears in Discussion direct messages to collect and manage support tickets.',
    'author': 'ASLA',
    'depends': ['mail', 'autoschool'],
    'data': [
        'security/ir.model.access.csv',
        'data/asla_bot_data.xml',
        'views/support_ticket_views.xml',
    ],
    'license': 'LGPL-3',
    'installable': True,
    'application': False,
}
