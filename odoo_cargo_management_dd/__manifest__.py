# -*- coding: utf-8 -*-
{
    "name": "Cargo Management",
    "summary": "Freight/logistics operations: bookings, rail/road/yard jobs, containers, wagons",
    "description": """
Cargo Management
================
Freight-forwarding and logistics operations for rail, road and yard cargo
movements, built on top of Sales/Accounting.

* Booking Orders covering first-mile/middle-mile/last-mile/long-haul/short-haul legs
* Automatic Sales Order and Freight Order generation per cargo item
* Rail, Road, Yard and Cross-Stuff job execution with status cascades
* Container and wagon tracking
* Master data: service types, job sequencing, shipping lines, commodities, cost types

Ported from the ERPNext "Cargo Management" app.
""",
    "version": "18.0.1.0.0",
    "category": "Inventory/Delivery",
    "author": "DeliveryDevs",
    "website": "https://deliverydevs.com",
    "support": "hello@deliverydevs.com",
    'license': 'OPL-1', # Odoo Enterprise Edition License
    "depends": [
        "sale_management",
        "account",
        "stock",
        "mail",
    ],
     'images': ['static/description/banner.gif'],
    "data": [
        "security/cargo_security.xml",
        "security/ir.model.access.csv",
        "security/cargo_multicompany_rules.xml",
        "data/cargo_sequences.xml",
        "data/cargo_master_data.xml",
        "views/cargo_master_data_views.xml",
        "views/cargo_booking_order_views.xml",
        "views/cargo_job_views.xml",
        "views/cargo_operations_views.xml",
        "views/cargo_menus.xml",
    ],
    "installable": True,
    "application": True,
    "icon": "/odoo_cargo_management_dd/static/description/icon.png",
}
