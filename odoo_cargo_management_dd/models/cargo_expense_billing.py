# -*- coding: utf-8 -*-
from odoo import models


class CargoJobExpenseBillingMixin(models.AbstractModel):
    """Shared port of the source's create_purchase_invoice /
    send_expense_invoice_notification, identical on Road and Yard jobs."""

    _name = "cargo.job.expense.billing.mixin"
    _description = "Cargo Job Expense Billing Mixin"

    _cargo_job_link_field = None  # set on the concrete subclass, e.g. "cargo_road_job_id"

    def _cargo_create_purchase_invoices(self):
        for rec in self:
            company = rec.freight_order_id.booking_order_id.company_id
            for expense in rec.expense_line_ids.filtered(lambda e: not e.purchase_invoice_created):
                if not expense.cost_type_id.product_id:
                    continue
                if not expense.supplier_id or expense.amount <= 0:
                    continue
                move = self.env["account.move"].create(
                    {
                        "move_type": "in_invoice",
                        "partner_id": expense.supplier_id.id,
                        "company_id": company.id,
                        "cargo_freight_order_id": rec.freight_order_id.id,
                        "cargo_booking_order_id": rec.freight_order_id.booking_order_id.id,
                        self._cargo_job_link_field: rec.id,
                        "invoice_line_ids": [
                            (0, 0, {
                                "product_id": expense.cost_type_id.product_id.id,
                                "quantity": 1,
                                "price_unit": expense.amount,
                            })
                        ],
                    }
                )
                expense.purchase_invoice_created = True
                expense.purchase_invoice_id = move.id

    def _cargo_send_expense_invoice_notification(self):
        billing_group = self.env.ref("account.group_account_invoice", raise_if_not_found=False)
        if not billing_group:
            return
        recipients = billing_group.users.mapped("email")
        recipients = [e for e in recipients if e]
        for rec in self:
            pending = rec.expense_line_ids.filtered(
                lambda e: e.invoiced and not e.sales_invoice_id and not e.notified
            )
            if not pending or not recipients:
                continue
            rows = "".join(
                f"<tr><td>{e.cost_type_id.display_name}</td><td>{e.amount}</td></tr>"
                for e in pending
            )
            body = (
                f"<p>Please create a Sales Invoice for Job: {rec.name}</p>"
                f"<ul><li><b>Booking Order:</b> {rec.freight_order_id.booking_order_id.name}</li>"
                f"<li><b>Freight Order:</b> {rec.freight_order_id.name}</li></ul>"
                f"<table border='1' cellpadding='5'><thead><tr><th>Expense Type</th>"
                f"<th>Amount</th></tr></thead><tbody>{rows}</tbody></table>"
            )
            self.env["mail.mail"].create(
                {
                    "subject": f"Pending Sales Invoice for Job: {rec.name}",
                    "body_html": body,
                    "email_to": ",".join(recipients),
                }
            ).send()
            pending.write({"notified": True})
