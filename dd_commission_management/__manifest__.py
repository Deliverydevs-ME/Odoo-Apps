{
    'name': 'Sales Commission Management System',
    'version': '20.0.1.0.0',
    'category': 'Human Resources/Payroll',
    'summary': 'Automated unit-based sales commission integrated with Payroll and Accounting ',
    'description': """
        Sales Commission Management System
        ==================================
        This module automates the calculation of sales commissions based on quantity slabs.
        
        Key Features:
        -------------
        * **Standardized Calculation**: Automates unit-based slab logic for total units sold.
        * **Accounting Integration**: Ensures full accrual-based accounting compliance (Dr Expense / Cr Payable).
        * **Payroll & Vendor Bills**: Seamlessly integrates with Payroll batches for employees and Vendor Bills for agents.
        * **Security & Controls**: Role-based access for Commission Users, Managers, and Accountants.
        * **Audit Readiness**: Built-in history tracking (Chatter) and duplicate prevention.
        
        Technical Specs:
        ---------------
        * Implements Global Commission Plan structure.
        * Supports Multi-company and Multi-currency.
        * Credit note adjustments automatically included in unit totals.
    """,
    'author': 'Deliverydevs',
    'website': 'https://deliverydevs.com/',
    'depends': [
        'base',
        'hr_payroll',
        'account',
        'sale_management'
    ],
    'images': ['static/description/banner.gif'],
    'data': [
        'security/ir.model.access.csv',
        'data/data.xml',
        'data/hr_salary_rule_data.xml',
        'views/views.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
    'license': 'OPL-1', # Odoo Enterprise Edition License
}
