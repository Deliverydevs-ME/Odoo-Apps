# -*- coding: utf-8 -*-
from odoo import api, fields, models
from odoo.exceptions import UserError


class CargoBookingCargoLine(models.Model):
    _name = "cargo.booking.cargo.line"
    _description = "Cargo Booking Order Cargo Detail Line"

    booking_order_id = fields.Many2one(
        "cargo.booking.order", string="Booking Order", ondelete="cascade"
    )
    product_id = fields.Many2one("product.product", string="Cargo Type", required=True)
    size = fields.Selection([("20", "20"), ("40", "40")], required=True)
    avg_weight = fields.Float(string="Avg Weight (ton)", required=True)
    bag_qty = fields.Integer(string="Bag Qty")
    bag_weight = fields.Float(string="Bag Weight")
    rate_type_id = fields.Many2one("uom.uom", string="Rate Type (UoM)", required=True)
    rate = fields.Float(required=True)
    qty = fields.Integer(required=True)
    amount = fields.Monetary(
        currency_field="currency_id", compute="_compute_amount", store=True, readonly=False
    )
    currency_id = fields.Many2one(
        related="booking_order_id.currency_id", string="Currency"
    )

    @api.depends("qty", "rate")
    def _compute_amount(self):
        for line in self:
            line.amount = (line.qty or 0) * (line.rate or 0)

    @api.constrains("qty", "rate", "avg_weight")
    def _check_cargo_numbers(self):
        for line in self:
            if line.qty <= 0:
                raise UserError("Cargo line quantity must be a positive number.")
            if line.rate < 0:
                raise UserError("Cargo line rate cannot be negative.")
            if line.avg_weight < 0:
                raise UserError("Cargo line average weight cannot be negative.")

    # Versioned billing contract fields (see utils/billing.py prepare_booking)
    billing_override = fields.Boolean(string="Manual Override")
    override_reason = fields.Char(string="Override Reason")
    override_amount = fields.Monetary(
        string="Override Amount", currency_field="currency_id"
    )
    effective_rate = fields.Monetary(
        string="Effective Rate", currency_field="currency_id", readonly=True
    )
    discrepancy_acknowledged = fields.Boolean(string="Discrepancy Acknowledged")
    billing_input_hash = fields.Char(readonly=True)
    native_amount = fields.Monetary(
        string="Native Amount", currency_field="currency_id", readonly=True
    )


class CargoBookingServiceLine(models.Model):
    _name = "cargo.booking.service.line"
    _description = "Cargo Booking Order Service Line"

    booking_order_id = fields.Many2one(
        "cargo.booking.order", string="Booking Order", ondelete="cascade"
    )
    misc_booking_order_id = fields.Many2one(
        "cargo.booking.order", string="Booking Order (Misc)", ondelete="cascade"
    )
    transport_mode = fields.Char()
    service_type_id = fields.Many2one("cargo.service.type", string="Service")
    applicable = fields.Boolean(default=False)
    service_name = fields.Char(readonly=True)


class CargoFreightJobLine(models.Model):
    _name = "cargo.freight.job.line"
    _description = "Cargo Freight Order Job Line"
    _order = "sequence"

    freight_order_id = fields.Many2one(
        "cargo.freight.order", string="Freight Order", ondelete="cascade"
    )
    sequence = fields.Integer(default=10)
    service_type_id = fields.Many2one("cargo.service.type", string="Job", required=True)
    status = fields.Selection(
        [
            ("draft", "Draft"),
            ("assigned", "Assigned"),
            ("in_progress", "In Progress"),
            ("completed", "Completed"),
            ("cancelled", "Cancelled"),
        ],
        default="draft",
    )
    start_location_id = fields.Many2one("stock.location", string="Start Location")
    end_location_id = fields.Many2one("stock.location", string="End Location")
    job_reference = fields.Reference(
        selection=[
            ("cargo.rail.job", "Rail Job"),
            ("cargo.road.job", "Road Job"),
            ("cargo.yard.job", "Yard Job"),
            ("cargo.cross.stuff.job", "Cross Stuff Job"),
        ],
        string="Job Record",
    )
    retired = fields.Boolean(readonly=True)


class CargoJobExpenseLine(models.Model):
    _name = "cargo.job.expense.line"
    _description = "Cargo Job Expense Line"

    rail_job_id = fields.Many2one("cargo.rail.job", ondelete="cascade")
    road_job_id = fields.Many2one("cargo.road.job", ondelete="cascade")
    yard_job_id = fields.Many2one("cargo.yard.job", ondelete="cascade")
    train_id = fields.Many2one("cargo.perform.middle.mile", ondelete="cascade")
    performance_id = fields.Many2one(
        "cargo.cross.stuff.performance", ondelete="cascade"
    )
    supplier_id = fields.Many2one("res.partner", string="Supplier")
    amount = fields.Monetary(currency_field="currency_id")
    currency_id = fields.Many2one("res.currency", default=lambda s: s.env.company.currency_id)
    remarks = fields.Char()
    cost_type_id = fields.Many2one("cargo.cost.type", string="Expense Type", required=True)
    invoiced = fields.Boolean(default=False)
    notified = fields.Boolean(default=False, readonly=True)
    slip = fields.Binary(string="Receipt/Slip")
    sales_invoice_id = fields.Many2one("account.move", string="Sales Invoice", readonly=True)
    container_id = fields.Many2one("cargo.container", string="Container")
    purchase_invoice_created = fields.Boolean(default=False)
    purchase_invoice_id = fields.Many2one(
        "account.move", string="Purchase Invoice", readonly=True
    )


class CargoMiddleMileWagonLine(models.Model):
    _name = "cargo.middle.mile.wagon.line"
    _description = "Cargo Perform Middle Mile - Wagon Formation Line"

    train_id = fields.Many2one(
        "cargo.perform.middle.mile", string="Train", ondelete="cascade"
    )
    wagon_id = fields.Many2one("cargo.wagon", string="Wagon")
    wagon_type_id = fields.Many2one("cargo.wagon.type", string="Wagon Type")
    loaded = fields.Boolean(default=False)
    status = fields.Char()


class CargoMiddleMileLoadingLine(models.Model):
    _name = "cargo.middle.mile.loading.line"
    _description = "Cargo Perform Middle Mile - Loading/Departure Line"

    train_id = fields.Many2one(
        "cargo.perform.middle.mile",
        string="Train",
        ondelete="cascade",
    )
    train_in_loading_id = fields.Many2one(
        "cargo.perform.middle.mile",
        string="Train (In Loading)",
        ondelete="cascade",
    )
    rail_job_id = fields.Many2one("cargo.rail.job", string="Rail Job")
    job_label = fields.Char(string="Job")
    container_id = fields.Many2one("cargo.container", string="Container")
    container_number = fields.Char(readonly=True)
    freight_order_ref = fields.Char(string="Freight Order", readonly=True)
    wagon_id = fields.Many2one("cargo.wagon", string="Wagon Number", readonly=True)
    size = fields.Char(readonly=True)
    weight = fields.Char(readonly=True)
    departed = fields.Boolean(default=False)
    loaded = fields.Boolean(default=False)


class CargoMiddleMileArrivalLine(models.Model):
    _name = "cargo.middle.mile.arrival.line"
    _description = "Cargo Perform Middle Mile - Arrival Line (copy)"

    train_id = fields.Many2one(
        "cargo.perform.middle.mile", string="Train", ondelete="cascade"
    )
    job_label = fields.Char(string="Job")
    rail_job_id = fields.Many2one("cargo.rail.job", string="Rail Job")
    container_id = fields.Many2one("cargo.container", string="Container")
    wagon_id = fields.Many2one("cargo.wagon", string="Wagon Number")
    received = fields.Boolean(default=False)
    container_number = fields.Char()
    freight_order_ref = fields.Char(string="Freight Order")


class CargoGroundedFilledLine(models.Model):
    _name = "cargo.grounded.filled.line"
    _description = "Cargo Perform Cross Stuff - Grounded Filled Container Line"

    performance_id = fields.Many2one(
        "cargo.cross.stuff.performance", string="Performance", ondelete="cascade"
    )
    container_id = fields.Many2one("cargo.container", string="Container", required=True)
    weight = fields.Float()
    empty_return_location_id = fields.Many2one(
        "stock.location", string="Empty Return Location"
    )
    weight_to_transfer = fields.Float()
    reference_container_id = fields.Many2one(
        "cargo.container", string="Reference Container"
    )
    fo_bags_qty = fields.Integer(string="FO Bags Qty")
    bags_to_transfer = fields.Integer()


class CargoVehicleRequestLine(models.Model):
    _name = "cargo.vehicle.request.line"
    _description = "Cargo Container or Vehicle Request Line"

    request_id = fields.Many2one(
        "cargo.vehicle.request", string="Request", ondelete="cascade"
    )
    qty = fields.Integer(required=True)
    size = fields.Selection(
        [("20", "20"), ("40", "40"), ("45", "45")], required=True
    )
    container_type_id = fields.Many2one(
        "cargo.container.type", string="Container Type", required=True
    )
    last_free_date = fields.Datetime()
    pickup_location_id = fields.Many2one("stock.location", string="Pickup Location")
    empty_return_location_id = fields.Many2one(
        "stock.location", string="Empty Return Location"
    )
