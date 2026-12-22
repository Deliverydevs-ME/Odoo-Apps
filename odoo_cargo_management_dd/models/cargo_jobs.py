# -*- coding: utf-8 -*-
from odoo import api, fields, models
from odoo.exceptions import UserError


JOB_STATUS = [
    ("draft", "Draft"),
    ("assigned", "Assigned"),
    ("completed", "Completed"),
    ("cancelled", "Cancelled"),
]


class CargoRailJob(models.Model):
    _name = "cargo.rail.job"
    _description = "Cargo Rail Job"
    _inherit = ["mail.thread"]
    _order = "id desc"

    name = fields.Char(default="New", copy=False, readonly=True)
    freight_order_id = fields.Many2one(
        "cargo.freight.order", string="Freight Order", required=True
    )
    job_type_id = fields.Many2one("cargo.service.type", string="Job Type")
    status = fields.Selection(JOB_STATUS, default="draft", tracking=True)
    sales_order_number = fields.Char(related="freight_order_id.sales_order_number")
    client_id = fields.Many2one("res.partner", string="Client")
    job_start_location_id = fields.Many2one("stock.location", string="Start Location")
    job_end_location_id = fields.Many2one("stock.location", string="End Location")
    container_id = fields.Many2one("cargo.container", string="Container")
    train_id = fields.Many2one("cargo.perform.middle.mile", string="Train")
    train_arrival_datetime = fields.Datetime()
    assigned_at = fields.Datetime(readonly=True)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = self.env["ir.sequence"].next_by_code(
                    "cargo.rail.job"
                ) or "New"
        return super().create(vals_list)

    def write(self, vals):
        res = super().write(vals)
        if self.env.context.get("cargo_skip_cascade"):
            return res
        for rec in self:
            rec = rec.with_context(cargo_skip_cascade=True)
            if rec.train_id and rec.status != "completed":
                train = rec.train_id
                matched = train.arrival_line_ids.filtered(
                    lambda l: l.received
                    and l.container_id.freight_order_id == rec.freight_order_id
                )
                if matched and rec.train_arrival_datetime:
                    rec._complete_and_cascade()
            if rec.freight_order_id:
                rec.freight_order_id._sync_job_status(
                    f"cargo.rail.job,{rec.id}", rec.status
                )
        return res

    def _complete_and_cascade(self):
        for rec in self:
            rec.status = "completed"
            rec._complete_next_gate_in(rec.train_arrival_datetime)

    def _complete_next_gate_in(self, arrival_time):
        """Mirrors the source's completeNextGateIn: when a Rail Job completes,
        the following job in the Freight Order's sequence, if it is a Gate In
        Yard Job, gets its gate_in timestamp stamped automatically."""
        for rec in self:
            lines = rec.freight_order_id.job_line_ids.sorted("sequence")
            idx = next(
                (i for i, l in enumerate(lines) if l.job_reference and f"{l.job_reference._name},{l.job_reference.id}" == f"cargo.rail.job,{rec.id}"),
                None,
            )
            if idx is not None and idx + 1 < len(lines):
                next_line = lines[idx + 1]
                if next_line.service_type_id.name == "Gate In" and next_line.job_reference:
                    yard_job = self.env[next_line.job_reference._name].browse(
                        next_line.job_reference.id
                    )
                    yard_job.gate_in = arrival_time


class CargoRoadJob(models.Model):
    _name = "cargo.road.job"
    _description = "Cargo Road Job"
    _inherit = ["mail.thread", "cargo.job.expense.billing.mixin"]
    _cargo_job_link_field = "cargo_road_job_id"
    _order = "id desc"

    name = fields.Char(default="New", copy=False, readonly=True)
    freight_order_id = fields.Many2one(
        "cargo.freight.order", string="Freight Order", required=True
    )
    job_type_id = fields.Many2one("cargo.service.type", string="Job Type")
    status = fields.Selection(JOB_STATUS, default="draft", tracking=True)
    sales_order_number = fields.Char(related="freight_order_id.sales_order_number")
    client_id = fields.Many2one("res.partner", string="Client")
    job_start_location_id = fields.Many2one("stock.location", string="Start Location")
    job_end_location_id = fields.Many2one("stock.location", string="End Location")
    container_id = fields.Many2one("cargo.container", string="Container")
    container_link_id = fields.Many2one(
        "cargo.container", string="Linked Container (Double 20)"
    )
    is_double_20 = fields.Boolean(string="Double 20'")
    driver_name = fields.Char()
    vehicle_number = fields.Char()
    vehicle_supplier_id = fields.Many2one("res.partner", string="Vehicle Supplier")
    pickup_arrival = fields.Datetime()
    pickup_departure = fields.Datetime()
    dropoff_arrival = fields.Datetime()
    dropoff_completed = fields.Datetime()
    assigned_at = fields.Datetime(readonly=True)
    expense_line_ids = fields.One2many(
        "cargo.job.expense.line", "road_job_id", string="Expenses"
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = self.env["ir.sequence"].next_by_code(
                    "cargo.road.job"
                ) or "New"
        return super().create(vals_list)

    @api.constrains(
        "pickup_arrival", "pickup_departure", "dropoff_arrival", "dropoff_completed"
    )
    def _check_date_order(self):
        for rec in self:
            dates = [
                rec.pickup_arrival,
                rec.pickup_departure,
                rec.dropoff_arrival,
                rec.dropoff_completed,
            ]
            actual = [d for d in dates if d]
            if actual != sorted(actual):
                raise UserError(
                    "Road performance timestamps must follow pickup arrival, "
                    "pickup departure, dropoff arrival and completion order."
                )
            booking_date = rec.freight_order_id.booking_order_id.sales_order_date
            if booking_date and any(d and d.date() < booking_date for d in actual):
                raise UserError(
                    "None of the Road Job timestamps should be before the "
                    "Booking Order date %s." % booking_date
                )

    def write(self, vals):
        res = super().write(vals)
        if self.env.context.get("cargo_skip_cascade"):
            return res
        for rec in self:
            rec = rec.with_context(cargo_skip_cascade=True)
            if (
                rec.vehicle_number
                and rec.vehicle_supplier_id
                and rec.pickup_arrival
                and rec.pickup_departure
                and rec.dropoff_arrival
                and rec.dropoff_completed
                and rec.status != "completed"
            ):
                rec.status = "completed"
                rec._complete_next_gate_in(rec.dropoff_completed)
            if rec.status == "assigned" and not rec.assigned_at:
                rec.assigned_at = fields.Datetime.now()
            if rec.expense_line_ids:
                rec._cargo_create_purchase_invoices()
                rec._cargo_send_expense_invoice_notification()
            if rec.freight_order_id:
                rec.freight_order_id._sync_job_status(
                    f"cargo.road.job,{rec.id}", rec.status
                )
        return res

    def _complete_next_gate_in(self, timestamp):
        for rec in self:
            lines = rec.freight_order_id.job_line_ids.sorted("sequence")
            idx = next(
                (i for i, l in enumerate(lines) if l.job_reference and f"{l.job_reference._name},{l.job_reference.id}" == f"cargo.road.job,{rec.id}"),
                None,
            )
            if idx is not None and idx + 1 < len(lines):
                next_line = lines[idx + 1]
                if next_line.service_type_id.name == "Gate In" and next_line.job_reference:
                    self.env[next_line.job_reference._name].browse(
                        next_line.job_reference.id
                    ).gate_in = timestamp

    def _complete_prev_gate_out(self, timestamp):
        for rec in self:
            lines = rec.freight_order_id.job_line_ids.sorted("sequence")
            idx = next(
                (i for i, l in enumerate(lines) if l.job_reference and f"{l.job_reference._name},{l.job_reference.id}" == f"cargo.road.job,{rec.id}"),
                None,
            )
            if idx is not None and idx - 1 >= 0:
                prev_line = lines[idx - 1]
                if prev_line.service_type_id.name == "Gate Out" and prev_line.job_reference:
                    self.env[prev_line.job_reference._name].browse(
                        prev_line.job_reference.id
                    ).gate_out = timestamp


class CargoYardJob(models.Model):
    _name = "cargo.yard.job"
    _description = "Cargo Yard Job"
    _inherit = ["mail.thread", "cargo.job.expense.billing.mixin"]
    _cargo_job_link_field = "cargo_yard_job_id"
    _order = "id desc"

    name = fields.Char(default="New", copy=False, readonly=True)
    freight_order_id = fields.Many2one(
        "cargo.freight.order", string="Freight Order", required=True
    )
    job_type_id = fields.Many2one("cargo.service.type", string="Job Type")
    status = fields.Selection(JOB_STATUS, default="draft", tracking=True)
    sales_order_number = fields.Char(related="freight_order_id.sales_order_number")
    client_id = fields.Many2one("res.partner", string="Client")
    job_start_location_id = fields.Many2one("stock.location", string="Start Location")
    job_end_location_id = fields.Many2one("stock.location", string="End Location")
    container_id = fields.Many2one("cargo.container", string="Container")
    gate_in = fields.Datetime()
    gate_out = fields.Datetime()
    assigned_at = fields.Datetime(readonly=True)
    expense_line_ids = fields.One2many(
        "cargo.job.expense.line", "yard_job_id", string="Expenses"
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = self.env["ir.sequence"].next_by_code(
                    "cargo.yard.job"
                ) or "New"
        return super().create(vals_list)

    def write(self, vals):
        res = super().write(vals)
        if self.env.context.get("cargo_skip_cascade"):
            return res
        for rec in self:
            rec = rec.with_context(cargo_skip_cascade=True)
            if rec.status == "completed":
                if rec.job_type_id.name == "Gate In" and not rec.gate_in:
                    rec.status = "assigned"
                if rec.job_type_id.name == "Gate Out" and not rec.gate_out:
                    rec.status = "assigned"
            if (rec.gate_in or rec.gate_out) and rec.status != "completed":
                rec.status = "completed"
            if rec.status == "assigned" and not rec.assigned_at:
                rec.assigned_at = fields.Datetime.now()
            if rec.expense_line_ids:
                rec._cargo_create_purchase_invoices()
                rec._cargo_send_expense_invoice_notification()
            if rec.freight_order_id:
                rec.freight_order_id._sync_job_status(
                    f"cargo.yard.job,{rec.id}", rec.status
                )
        return res


class CargoCrossStuffJob(models.Model):
    _name = "cargo.cross.stuff.job"
    _description = "Cargo Cross Stuff Job"
    _inherit = ["mail.thread"]
    _order = "id desc"

    name = fields.Char(default="New", copy=False, readonly=True)
    freight_order_id = fields.Many2one(
        "cargo.freight.order", string="Freight Order", required=True
    )
    job_type_id = fields.Many2one("cargo.service.type", string="Job Type")
    status = fields.Selection(JOB_STATUS, default="draft", tracking=True)
    sales_order_number = fields.Char(related="freight_order_id.sales_order_number")
    client_id = fields.Many2one("res.partner", string="Client")
    container_id = fields.Many2one("cargo.container", string="Container")
    cross_stuff_location_id = fields.Many2one(
        "stock.location", string="Cross Stuff Performance Location"
    )
    performance_id = fields.Many2one(
        "cargo.cross.stuff.performance", string="Performance Details"
    )
    assigned_at = fields.Datetime(readonly=True)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = self.env["ir.sequence"].next_by_code(
                    "cargo.cross.stuff.job"
                ) or "New"
        return super().create(vals_list)

    def write(self, vals):
        res = super().write(vals)
        if self.env.context.get("cargo_skip_cascade"):
            return res
        for rec in self:
            rec = rec.with_context(cargo_skip_cascade=True)
            if rec.performance_id and rec.status != "completed":
                rec.status = "completed"
            if rec.freight_order_id:
                rec.freight_order_id._sync_job_status(
                    f"cargo.cross.stuff.job,{rec.id}", rec.status
                )
        return res
