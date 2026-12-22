# -*- coding: utf-8 -*-
from odoo import api, fields, models


class CargoTransportMode(models.Model):
    _name = "cargo.transport.mode"
    _description = "Cargo Transport Mode"
    _order = "name"

    name = fields.Char(required=True)
    mode = fields.Selection([("rail", "Rail"), ("road", "Road")], required=True)

    _sql_constraints = [
        ("name_uniq", "unique(name)", "This transport mode already exists."),
    ]


class CargoContainerType(models.Model):
    _name = "cargo.container.type"
    _description = "Cargo Container Type"
    _order = "name"

    name = fields.Char(required=True)
    size = fields.Integer(string="Size (ft)")
    length_m = fields.Float(string="Length (m)")
    width_m = fields.Float(string="Width (m)")
    height_m = fields.Float(string="Height (m)")
    capacity_m3 = fields.Integer(string="Capacity (m3)")
    tare_weight_kg = fields.Integer(string="Tare Weight (kg)")
    max_cargo_weight_kg = fields.Integer(string="Max Cargo Weight (kg)")


class CargoShippingLine(models.Model):
    _name = "cargo.shipping.line"
    _description = "Cargo Shipping Line"
    _order = "name"

    name = fields.Char(required=True)

    _sql_constraints = [
        ("name_uniq", "unique(name)", "This shipping line already exists."),
    ]


class CargoCommodity(models.Model):
    _name = "cargo.commodity"
    _description = "Cargo Commodity"
    _order = "name"

    name = fields.Selection(
        [
            ("bulk_goods", "Bulk Goods"),
            ("manufactured", "Manufactured"),
            ("consumer_goods", "Consumer Goods"),
            ("non_perishable_food", "Non Perishable Food"),
            ("industrial", "Industrial"),
        ],
        required=True,
    )

    _sql_constraints = [
        ("name_uniq", "unique(name)", "This commodity already exists."),
    ]


class CargoCostType(models.Model):
    _name = "cargo.cost.type"
    _description = "Cargo Cost Type"
    _order = "name"

    name = fields.Char(required=True, string="Cost Name")
    job_mode = fields.Selection(
        [
            ("train_job", "Train Job"),
            ("truck_job", "Truck Job"),
            ("yard_job", "Yard Job"),
            ("cross_stuff_job", "Cross Stuff Job"),
        ],
        required=True,
    )
    fixed = fields.Boolean(string="Fixed")
    product_id = fields.Many2one("product.product", string="Invoicing Item")
    cost = fields.Float()
    movement_type = fields.Selection([("up", "Up"), ("down", "Down")])
    location_id = fields.Many2one("stock.location", string="Location")
    company_id = fields.Many2one("res.company", string="Company")
    supplier_id = fields.Many2one("res.partner", string="Supplier")
    is_rail_freight = fields.Boolean(string="Rail Freight Cost")

    _sql_constraints = [
        ("name_uniq", "unique(name)", "This cost type already exists."),
    ]


class CargoServiceType(models.Model):
    _name = "cargo.service.type"
    _description = "Cargo Service Type"
    _order = "name"

    name = fields.Char(required=True)
    transport_mode_id = fields.Many2one("cargo.transport.mode", string="Transport Mode")
    applicable = fields.Boolean(default=False)
    job_type = fields.Selection(
        [
            ("road", "Road"),
            ("rail", "Rail"),
            ("yard", "Yard"),
            ("cross_stuff", "Cross Stuff"),
        ],
        required=True,
    )
    miscellaneous = fields.Boolean(default=False)
    company_id = fields.Many2one("res.company", string="Company")


class CargoJobSequence(models.Model):
    _name = "cargo.job.sequence"
    _description = "Cargo Job Sequence"
    _order = "sequence, id"

    sequence = fields.Integer(required=True)
    transport_mode_id = fields.Many2one(
        "cargo.transport.mode", string="Transport Mode", required=True
    )
    sales_order_type = fields.Selection(
        [("domestic", "Domestic"), ("import", "Import"), ("export", "Export")],
        required=True,
    )
    service_type_id = fields.Many2one("cargo.service.type", string="Service Type")
    company_id = fields.Many2one("res.company", string="Company")


class CargoWagonType(models.Model):
    _name = "cargo.wagon.type"
    _description = "Cargo Wagon Type (class of rolling stock)"
    _order = "name"

    name = fields.Char(required=True)
    kind = fields.Selection(
        [
            ("small", "Small"),
            ("conventional", "Conventional"),
            ("large", "Large"),
            ("dummy", "Dummy"),
            ("break", "Break"),
        ]
    )
    size = fields.Selection([("20", "20"), ("40", "40"), ("60", "60")])
    max_weight_ton = fields.Float()
    state = fields.Selection(
        [
            ("empty", "Empty"),
            ("loaded", "Loaded"),
            ("derailed", "Derailed"),
            ("maintenance", "Maintenance"),
        ],
        default="empty",
    )
    max_count = fields.Integer()


class CargoWagon(models.Model):
    _name = "cargo.wagon"
    _description = "Cargo Wagon (physical rolling stock instance)"
    _order = "name"

    name = fields.Char(required=True, string="Wagon Number")
    wagon_type_id = fields.Many2one("cargo.wagon.type", string="Type", required=True)
    train_id = fields.Many2one("cargo.perform.middle.mile", string="Train")
    loaded = fields.Boolean(default=False)
    status = fields.Selection(
        [
            ("loaded", "Loaded"),
            ("in_transit", "In Transit"),
            ("received", "Received"),
            ("derailed", "Derailed"),
        ]
    )

    _sql_constraints = [
        ("name_uniq", "unique(name)", "This wagon number already exists."),
    ]


class CargoContainer(models.Model):
    _name = "cargo.container"
    _description = "Cargo Container (physical container instance)"
    _order = "container_number"
    _rec_name = "container_number"

    container_number = fields.Char(required=True)
    container_type_id = fields.Many2one("cargo.container.type", string="Container Type")
    status = fields.Selection([("empty", "Empty"), ("filled", "Filled")])
    state = fields.Selection(
        [
            ("loaded", "Loaded"),
            ("in_transit", "In Transit"),
            ("gate_in", "Gate In"),
            ("gate_out", "Gate Out"),
            ("delivered", "Delivered"),
        ]
    )
    active_job_reference = fields.Char(string="Active Job ID")
    location_id = fields.Many2one("stock.location", string="Location")
    next_location_id = fields.Many2one("stock.location", string="Next Location")
    freight_order_id = fields.Many2one(
        "cargo.freight.order", string="Freight Order", readonly=True
    )
    booking_order_id = fields.Many2one("cargo.booking.order", string="Booking Order")
