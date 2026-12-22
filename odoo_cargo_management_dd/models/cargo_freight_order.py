# -*- coding: utf-8 -*-
import re

from odoo import api, fields, models
from odoo.exceptions import UserError

CONTAINER_NUMBER_RE = re.compile(r"^[A-Z]{4}\d{7}$")

JOB_MODEL_BY_TYPE = {
    "rail": "cargo.rail.job",
    "road": "cargo.road.job",
    "yard": "cargo.yard.job",
    "cross_stuff": "cargo.cross.stuff.job",
}


class CargoFreightOrder(models.Model):
    _name = "cargo.freight.order"
    _description = "Cargo Freight Order"
    _inherit = ["mail.thread"]
    _order = "id desc"

    name = fields.Char(string="Freight Order Number", default="New", copy=False, readonly=True)
    booking_order_id = fields.Many2one(
        "cargo.booking.order", string="Booking Order", required=True
    )
    sales_order_number = fields.Char(related="booking_order_id.name", store=True)
    client_id = fields.Many2one("res.partner", string="Client")
    weight = fields.Float()
    bag_qty = fields.Integer()
    rate = fields.Float()
    rate_type_id = fields.Many2one("uom.uom", string="Rate Type")
    size = fields.Selection([("20", "20"), ("40", "40")])
    cargo_detail_reference_id = fields.Many2one(
        "cargo.booking.cargo.line", string="Cargo Detail Reference"
    )
    cargo_contracted_revenue = fields.Monetary(currency_field="currency_id")
    currency_id = fields.Many2one(
        related="booking_order_id.currency_id", string="Currency"
    )
    cargo_billing_version = fields.Boolean(related="booking_order_id.cargo_billing_version")

    container_number = fields.Char()
    container_type_id = fields.Many2one("cargo.container.type", string="Container Type")
    seal_number = fields.Char(string="Seal No")
    documents_received = fields.Datetime()
    bounded = fields.Boolean()
    mm_completed = fields.Boolean(string="MM Completed")
    next_job = fields.Char(readonly=True)
    last_job = fields.Char(readonly=True)
    status = fields.Selection(
        [
            ("draft", "Draft"),
            ("assigned", "Assigned"),
            ("cross_stuff", "Cross Stuff"),
            ("in_progress", "In Progress"),
            ("completed", "Completed"),
        ],
        default="draft",
        tracking=True,
    )

    job_line_ids = fields.One2many(
        "cargo.freight.job.line", "freight_order_id", string="Jobs"
    )
    container_id = fields.Many2one(
        "cargo.container", string="Container", compute="_compute_container_id", store=True
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = self.env["ir.sequence"].next_by_code(
                    "cargo.freight.order"
                ) or "New"
        records = super().create(vals_list)
        records._generate_jobs()
        return records

    def unlink(self):
        for rec in self:
            if rec.status == "draft":
                rec._delete_all_jobs()
            elif rec.status == "assigned":
                rec._delete_all_jobs()
                rec._delete_container()
            elif rec.status in ("in_progress", "completed"):
                if rec._has_jobs():
                    raise UserError(
                        "This Freight Order cannot be deleted, please delete "
                        "all the linked Jobs first."
                    )
                rec._delete_container()
        return super().unlink()

    def write(self, vals):
        res = super().write(vals)
        if self.env.context.get("cargo_skip_cascade"):
            return res
        for rec in self:
            rec = rec.with_context(cargo_skip_cascade=True)
            rec._check_job_status()
            if rec.container_type_id and rec.weight:
                rec._validate_container_weight()
            if rec.container_number and rec.container_type_id and rec.documents_received:
                rec._validate_container_number()
                rec._create_or_update_container()
        return res

    # -- Job generation -------------------------------------------------

    def _generate_jobs(self):
        for rec in self:
            for line in rec.job_line_ids:
                if line.job_reference:
                    continue
                job_type = line.service_type_id.job_type
                model_name = JOB_MODEL_BY_TYPE.get(job_type)
                if not model_name:
                    continue
                job = self.env[model_name].create(
                    {
                        "freight_order_id": rec.id,
                        "job_type_id": line.service_type_id.id,
                        "status": "draft",
                        "sales_order_number": rec.sales_order_number,
                        "client_id": rec.client_id.id,
                        **(
                            {
                                "job_start_location_id": line.start_location_id.id,
                                "job_end_location_id": line.end_location_id.id,
                            }
                            if job_type != "cross_stuff"
                            else {"cross_stuff_location_id": line.start_location_id.id}
                        ),
                    }
                )
                line.job_reference = f"{model_name},{job.id}"
            if rec.job_line_ids:
                first = rec.job_line_ids.sorted("sequence")[0]
                rec.next_job = first.service_type_id.name

    # -- Status aggregation ----------------------------------------------

    def _check_job_status(self):
        for rec in self:
            if not rec.job_line_ids:
                rec.status = "draft"
                continue
            statuses = rec.job_line_ids.mapped("status")
            if all(s == "completed" for s in statuses):
                rec.status = "completed"
            elif any(s == "completed" for s in statuses):
                rec.status = "in_progress"
            elif "assigned" in statuses and all(
                s in ("draft", "assigned") for s in statuses
            ):
                rec.status = "assigned"
            elif all(s == "draft" for s in statuses):
                rec.status = "draft"

    def _sync_job_status(self, job_reference, new_status):
        """Mirror a job's own status onto its Freight Order job line, then
        recompute the Freight Order's aggregate status and next/last job.
        This was the missing link behind D-07: jobs reached "completed" on
        themselves, but nothing ever wrote that back onto the job line the
        Freight Order and the cancel guard actually read."""
        self.ensure_one()
        rec = self.with_context(cargo_skip_cascade=True)
        line = rec.job_line_ids.filtered(
            lambda l: l.job_reference
            and f"{l.job_reference._name},{l.job_reference.id}" == job_reference
        )
        if line:
            line.write({"status": new_status})
        rec._check_job_status()
        lines = rec.job_line_ids.sorted("sequence")
        pending = lines.filtered(lambda l: l.status != "completed")
        completed = lines.filtered(lambda l: l.status == "completed")
        rec.next_job = pending[0].service_type_id.name if pending else False
        rec.last_job = completed[-1].service_type_id.name if completed else False

    # -- Container handling ------------------------------------------------

    def _validate_container_number(self):
        for rec in self:
            if not CONTAINER_NUMBER_RE.match(rec.container_number or ""):
                raise UserError(
                    "Container number must be 4 uppercase letters followed by 7 digits."
                )

    @api.depends("container_number")
    def _compute_container_id(self):
        for rec in self:
            rec.container_id = self.env["cargo.container"].search(
                [
                    ("container_number", "=", rec.container_number),
                    ("freight_order_id", "=", rec.id),
                ],
                limit=1,
            )

    def _validate_container_weight(self):
        for rec in self:
            max_weight = rec.container_type_id.max_cargo_weight_kg
            if max_weight and rec.weight > max_weight:
                raise UserError(f"Container Weight must be less than {max_weight}.")

    def _create_or_update_container(self):
        for rec in self:
            if rec.container_id:
                continue
            lines = rec.job_line_ids.sorted("sequence")
            container = self.env["cargo.container"].create(
                {
                    "container_number": rec.container_number,
                    "container_type_id": rec.container_type_id.id,
                    "status": "empty" if rec.name.startswith("CFO") else "filled",
                    "freight_order_id": rec.id,
                    "booking_order_id": rec.booking_order_id.id,
                    "location_id": lines[0].start_location_id.id if lines else False,
                    "next_location_id": (
                        lines[1].start_location_id.id
                        if len(lines) > 1
                        else (lines[0].end_location_id.id if lines else False)
                    ),
                }
            )
            rec.container_id = container
            rec._update_container_in_jobs()

    def _update_container_in_jobs(self):
        for rec in self:
            if not (rec.container_number and rec.container_type_id and rec.documents_received):
                continue
            for model_name in JOB_MODEL_BY_TYPE.values():
                jobs = self.env[model_name].search(
                    [("freight_order_id", "=", rec.id), ("status", "!=", "completed")]
                )
                jobs.write({"container_id": rec.container_id.id, "status": "assigned"})

    def _has_jobs(self):
        for rec in self:
            for model_name in JOB_MODEL_BY_TYPE.values():
                if self.env[model_name].search_count(
                    [("freight_order_id", "=", rec.id)]
                ):
                    return True
        return False

    def _delete_all_jobs(self):
        for rec in self:
            for model_name in JOB_MODEL_BY_TYPE.values():
                self.env[model_name].search(
                    [("freight_order_id", "=", rec.id)]
                ).unlink()

    def _delete_container(self):
        for rec in self:
            self.env["cargo.container"].search(
                [("freight_order_id", "=", rec.id)]
            ).unlink()
