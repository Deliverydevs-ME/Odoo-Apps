# -*- coding: utf-8 -*-
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError


class CargoBookingOrder(models.Model):
    _name = "cargo.booking.order"
    _description = "Cargo Booking Order"
    _inherit = ["mail.thread"]
    _order = "id desc"

    name = fields.Char(default="New", copy=False, readonly=True)
    sales_order_date = fields.Date(required=True, default=fields.Date.context_today)
    sales_order_type = fields.Selection(
        [("import", "Import"), ("export", "Export"), ("domestic", "Domestic")],
        required=True,
    )
    transport_mode_id = fields.Many2one(
        "cargo.transport.mode", string="Transport Mode", required=True
    )
    customer_id = fields.Many2one("res.partner", string="Customer", required=True)
    cargo_owner_id = fields.Many2one("res.partner", string="Cargo Owner")
    bill_to_id = fields.Many2one("res.partner", string="Bill To")
    company_id = fields.Many2one(
        "res.company", string="Company", default=lambda s: s.env.company, required=True
    )
    currency_id = fields.Many2one(related="company_id.currency_id")
    sales_person_id = fields.Many2one("res.users", string="Sales Person")

    bill_of_landing_number = fields.Char(string="Bill of Lading Number")
    shipping_line_id = fields.Many2one("cargo.shipping.line", string="Shipping Line")
    commodity_id = fields.Many2one("cargo.commodity", string="Commodity")
    demurrage_date = fields.Date()
    delivery_date = fields.Date(required=True)

    cargo_billing_version = fields.Boolean(
        string="Versioned Billing", help="Use the versioned billing contract on cargo lines."
    )
    cargo_line_ids = fields.One2many(
        "cargo.booking.cargo.line", "booking_order_id", string="Cargo Details"
    )
    service_line_ids = fields.One2many(
        "cargo.booking.service.line",
        "booking_order_id",
        string="Services",
        domain=[("misc_booking_order_id", "=", False)],
    )
    misc_service_line_ids = fields.One2many(
        "cargo.booking.service.line",
        "misc_booking_order_id",
        string="Miscellaneous Services",
    )

    # -- Journey legs: 14 location fields, same set as the source ----------
    pickup_location_id = fields.Many2one("stock.location", string="Pickup Location")
    dropoff_location_id = fields.Many2one("stock.location", string="Dropoff Location")
    mm_loading_station_id = fields.Many2one("stock.location", string="MM Loading Station")
    mm_offloading_station_id = fields.Many2one(
        "stock.location", string="MM Offloading Station"
    )
    fm_pickup_location_id = fields.Many2one("stock.location", string="First Mile Pickup")
    fm_dropoff_location_id = fields.Many2one("stock.location", string="First Mile Dropoff")
    lm_pickup_location_id = fields.Many2one("stock.location", string="Last Mile Pickup")
    lm_dropoff_location_id = fields.Many2one("stock.location", string="Last Mile Dropoff")
    long_haul_pickup_location_id = fields.Many2one(
        "stock.location", string="Long Haul Pickup"
    )
    long_haul_dropoff_location_id = fields.Many2one(
        "stock.location", string="Long Haul Dropoff"
    )
    short_haul_pickup_location_id = fields.Many2one(
        "stock.location", string="Short Haul Pickup"
    )
    short_haul_dropoff_location_id = fields.Many2one(
        "stock.location", string="Short Haul Dropoff"
    )
    empty_pickup_location_id = fields.Many2one("stock.location", string="Empty Pickup")
    empty_pickup_dropoff_location_id = fields.Many2one(
        "stock.location", string="Empty Pickup Dropoff"
    )
    empty_return_pickup_location_id = fields.Many2one(
        "stock.location", string="Empty Return Pickup"
    )
    empty_return_dropoff_location_id = fields.Many2one(
        "stock.location", string="Empty Return Dropoff"
    )
    location_of_cross_stuff_id = fields.Many2one(
        "cargo.service.type", string="Location of Cross Stuff"
    )

    total = fields.Monetary(
        currency_field="currency_id", compute="_compute_total", store=True, readonly=False
    )
    state = fields.Selection(
        [("draft", "Draft"), ("confirmed", "Confirmed"), ("cancelled", "Cancelled")],
        default="draft",
        tracking=True,
    )
    amended_from_id = fields.Many2one(
        "cargo.booking.order", string="Amended From", readonly=True
    )
    sale_order_id = fields.Many2one("sale.order", string="Sales Order", readonly=True)
    freight_order_ids = fields.One2many(
        "cargo.freight.order", "booking_order_id", string="Freight Orders"
    )

    _LOCATION_FIELD_BY_SERVICE = {
        "First Mile": ("fm_pickup_location_id", "fm_dropoff_location_id"),
        "Middle Mile": ("mm_loading_station_id", "mm_offloading_station_id"),
        "Last Mile": ("lm_pickup_location_id", "lm_dropoff_location_id"),
        "Empty Pickup": ("empty_pickup_location_id", "empty_pickup_dropoff_location_id"),
        "Empty Return": (
            "empty_return_pickup_location_id",
            "empty_return_dropoff_location_id",
        ),
        "Long Haul": ("long_haul_pickup_location_id", "long_haul_dropoff_location_id"),
        "Short Haul": ("short_haul_pickup_location_id", "short_haul_dropoff_location_id"),
        # Gate In/Gate Out/Shifting have no dedicated leg fields of their own
        # (unlike the named legs above) -- fall back to the booking's
        # generic pickup/dropoff fields when selected directly as a service.
        "Gate In": ("pickup_location_id", "dropoff_location_id"),
        "Gate Out": ("pickup_location_id", "dropoff_location_id"),
        "Shifting": ("pickup_location_id", "dropoff_location_id"),
    }

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = self.env["ir.sequence"].next_by_code(
                    "cargo.booking.order"
                ) or "New"
        return super().create(vals_list)

    @api.constrains("sales_order_date")
    def _check_sales_order_date(self):
        today = fields.Date.context_today(self)
        for rec in self:
            if rec.sales_order_date > today:
                raise UserError("Sales Order Date cannot be in the future.")
            if rec.sales_order_date < today - timedelta(days=5):
                raise UserError("Sales Order Date cannot be older than 5 days.")

    @api.depends("cargo_line_ids.amount")
    def _compute_total(self):
        for rec in self:
            rec.total = sum(rec.cargo_line_ids.mapped("amount"))

    @api.constrains("sales_order_date", "delivery_date")
    def _check_delivery_date(self):
        for rec in self:
            if rec.delivery_date and rec.sales_order_date and rec.delivery_date < rec.sales_order_date:
                raise UserError("Delivery Date cannot be before the Sales Order Date.")

    def _check_sales_person(self):
        for rec in self:
            if not rec.sales_person_id:
                raise UserError(
                    "Cannot save, please assign a sales person to the customer."
                )

    # -- Confirm / submit --------------------------------------------------

    def action_confirm(self):
        self._check_sales_person()
        for rec in self:
            if not rec.cargo_line_ids:
                raise UserError(
                    "Add at least one Cargo Detail line before confirming."
                )
            if not rec.service_line_ids.filtered("applicable"):
                raise UserError(
                    "Mark at least one Service as Applicable before confirming."
                )
            try:
                rec._create_and_confirm_sale_order()
                rec._create_vehicle_requests()
                rec._create_freight_orders()
                rec.state = "confirmed"
            except Exception as exc:
                raise UserError(f"Booking Order confirmation failed due to: {exc}")

    def _create_and_confirm_sale_order(self):
        for rec in self:
            order = self.env["sale.order"].create(
                {
                    "partner_id": rec.bill_to_id.id or rec.customer_id.id,
                    "company_id": rec.company_id.id,
                    "date_order": rec.sales_order_date,
                    "cargo_booking_order_id": rec.id,
                    "order_line": [
                        (0, 0, rec._sale_order_line_values(line))
                        for line in rec.cargo_line_ids
                    ],
                }
            )
            rec.sale_order_id = order

    def _sale_order_line_values(self, cargo_line):
        location_str = self._journey_description()
        return {
            "product_id": cargo_line.product_id.id,
            "product_uom_qty": cargo_line.qty,
            "price_unit": cargo_line.effective_rate or cargo_line.rate,
            "product_uom": cargo_line.rate_type_id.id,
            "name": (
                f"{cargo_line.product_id.display_name}: Transport Mode: "
                f"{self.transport_mode_id.name}, Container Size: {cargo_line.size}, "
                f"Avg Weight: {cargo_line.avg_weight or cargo_line.bag_weight} Tons, "
                f"BOL: {self.bill_of_landing_number or ''}, Location: {location_str}"
            ),
        }

    def _journey_description(self):
        self.ensure_one()
        start = (
            self.fm_pickup_location_id
            or self.long_haul_pickup_location_id
            or self.short_haul_pickup_location_id
            or self.mm_loading_station_id
        )
        end = (
            self.lm_dropoff_location_id
            or self.short_haul_dropoff_location_id
            or self.long_haul_dropoff_location_id
            or self.mm_offloading_station_id
        )
        return f"from {start.display_name} to {end.display_name}" if start and end else ""

    def _create_vehicle_requests(self):
        for rec in self:
            for service in rec.misc_service_line_ids.filtered("applicable"):
                label = service.service_type_id.name
                location = rec._get_pickup_location(label)
                if not location:
                    raise UserError("Cross-Stuff request location is missing.")
                self.env["cargo.vehicle.request"].create(
                    {
                        "booking_order_id": rec.id,
                        "yard_location_id": location.id,
                        "request_date": rec.sales_order_date,
                    }
                )

    def _create_freight_orders(self):
        for rec in self:
            for cargo_line in rec.cargo_line_ids:
                for allocation_index in range(int(cargo_line.qty or 0)):
                    rec._create_freight_order(cargo_line, allocation_index)

    def _create_freight_order(self, cargo_line, allocation_index=0):
        applicable = self.service_line_ids.filtered("applicable")
        ordered = self._ordered_services(applicable)
        job_lines = []
        sequence = 10
        for service in ordered:
            label = service.service_type_id.name
            start = self._get_pickup_location(label)
            end = self._get_dropoff_location(label)
            if not start:
                raise UserError(f"Start location for service {label} is missing.")
            if label == "Middle Mile":
                gate_in = self._find_service_type("Gate In")
                gate_out = self._find_service_type("Gate Out")
                if gate_in:
                    job_lines.append(
                        (0, 0, {
                            "sequence": sequence, "service_type_id": gate_in.id,
                            "start_location_id": start.id, "end_location_id": start.id,
                        })
                    )
                    sequence += 10
                if gate_out:
                    job_lines.append(
                        (0, 0, {
                            "sequence": sequence, "service_type_id": gate_out.id,
                            "start_location_id": start.id, "end_location_id": start.id,
                        })
                    )
                    sequence += 10
            job_lines.append(
                (0, 0, {
                    "sequence": sequence,
                    "service_type_id": service.service_type_id.id,
                    "start_location_id": start.id,
                    "end_location_id": end.id if end else start.id,
                })
            )
            sequence += 10

        self.env["cargo.freight.order"].create(
            {
                "booking_order_id": self.id,
                "client_id": self.customer_id.id,
                "weight": cargo_line.avg_weight
                or (cargo_line.bag_weight * cargo_line.bag_qty / 1000 if cargo_line.bag_qty else 0),
                "bag_qty": cargo_line.bag_qty,
                "rate": cargo_line.rate,
                "rate_type_id": cargo_line.rate_type_id.id,
                "size": cargo_line.size,
                "cargo_detail_reference_id": cargo_line.id if self.cargo_billing_version else False,
                "cargo_contracted_revenue": cargo_line.native_amount if self.cargo_billing_version else 0,
                "cargo_billing_version": self.cargo_billing_version,
                "job_line_ids": job_lines,
            }
        )

    def _get_pickup_location(self, label):
        if label == "Cross Stuff":
            before = self.location_of_cross_stuff_id.name
            return self._get_pickup_location(before) if before != "Cross Stuff" else None
        field = self._LOCATION_FIELD_BY_SERVICE.get(label)
        return self[field[0]] if field else None

    def _get_dropoff_location(self, label):
        if label == "Cross Stuff":
            return None
        field = self._LOCATION_FIELD_BY_SERVICE.get(label)
        return self[field[1]] if field else None

    def _find_service_type(self, name):
        return self.env["cargo.service.type"].search(
            [("name", "=", name), ("company_id", "in", [self.company_id.id, False])],
            limit=1,
        )

    def _ordered_services(self, selected_lines):
        """Simplified port of utils/configuration.py's ordered_services():
        resolves the Company+mode+order-type job sequence and orders the
        selected service lines accordingly. The source's ambiguous-match
        detection for ad-hoc (non-catalog) services is a follow-up
        refinement."""
        sequence_rows = self.env["cargo.job.sequence"].search(
            [
                ("transport_mode_id", "=", self.transport_mode_id.id),
                ("sales_order_type", "=", self.sales_order_type),
                ("company_id", "in", [self.company_id.id, False]),
            ],
            order="sequence asc",
        )
        by_service = {line.service_type_id.id: line for line in selected_lines}
        ordered = []
        for row in sequence_rows:
            line = by_service.pop(row.service_type_id.id, None)
            if line:
                ordered.append(line)
        ordered.extend(by_service.values())
        return ordered

    # -- Cancel --------------------------------------------------------

    def action_cancel(self):
        for rec in self:
            rec._before_cancel_guard()
            rec._cancel_and_delete_freight_orders()
            rec._cancel_and_delete_sale_order()
            rec._cancel_and_delete_requests()
            rec.state = "cancelled"

    def _before_cancel_guard(self):
        for rec in self:
            if rec.sale_order_id and rec.sale_order_id.state not in ("draft", "sent", "cancel"):
                raise UserError(
                    "Submitted Sales Orders must be handled through their native "
                    "cancellation process before cancelling this Booking."
                )
            for fo in rec.freight_order_ids:
                if fo.status != "draft":
                    raise UserError(
                        "Only unstarted draft Cargo work can be cancelled automatically."
                    )

    def _cancel_and_delete_freight_orders(self):
        for rec in self:
            for fo in rec.freight_order_ids:
                if fo.status != "draft":
                    raise UserError(
                        f"Cannot cancel Booking Order because related Freight "
                        f"Order {fo.name} is not in 'Draft' status."
                    )
            rec.freight_order_ids.unlink()

    def _cancel_and_delete_sale_order(self):
        for rec in self:
            order = rec.sale_order_id
            if order and order.state == "draft":
                order.with_context(cargo_booking_cancel=True).unlink()

    def _cancel_and_delete_requests(self):
        for rec in self:
            requests = self.env["cargo.vehicle.request"].search(
                [("booking_order_id", "=", rec.id)]
            )
            if any(r.state == "submitted" for r in requests):
                raise UserError(
                    "Cannot cancel Booking Order because related Requests are submitted."
                )
            requests.unlink()
