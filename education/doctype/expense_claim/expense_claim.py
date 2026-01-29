# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

import frappe # type: ignore
from frappe.model.document import Document # type: ignore
from frappe.utils import nowdate # type: ignore

class ExpenseClaim(Document):
    def validate(self):
        self.check_duplicate_expense_claim()
        
    def check_duplicate_expense_claim(self):
        for row in self.table_kndx:
            filters = {
                "expense_date": row.expense_date,
                "amount": row.amount,
                "parenttype": "Expense Claim",
                "docstatus": ["!=", 2]
            }

            if self.name:
                filters["parent"] = ["!=", self.name]

            # frappe.log_error(str(filters), "Duplicate Claim Debug")

            if frappe.db.exists("Expenses", filters):
                frappe.throw(
                    f"expense date {row.expense_date} and amount {row.amount} already claimed in another Expense Claim."
                )

@frappe.whitelist()
def send_expense_mail(expense_name):
    try:
        doc = frappe.get_doc("Expense Claim", expense_name)

        # 1️⃣ Log execution
        frappe.log_error(
            "Expense Claim Mail Triggered",
            f"Doc: {doc.name}, Approver: {doc.expenses_approver}"
        )

        # 2️⃣ Check approver
        if not doc.expenses_approver:
            return {"status": "failed", "message": "Expenses Approver not selected"}

        # 3️⃣ Get approver email
        approver_email = frappe.db.get_value(
            "User",
            doc.expenses_approver,
            "email"
        )

        if not approver_email:
            frappe.log_error(
                "Expense Claim Mail FAILED",
                f"Approver has no email configured: {doc.expenses_approver}"
            )
            return {"status": "failed", "message": "Approver email not found"}

        # 4️⃣ Build expense details
        total_amount = 0
        expense_details = ""

        for row in doc.table_kndx:
            if row.amount:
                total_amount += row.amount

            expense_details += (
                "<b>Date:</b> " + str(row.expense_date) + "<br>"
                "<b>Amount:</b> " + str(row.amount) + "<br>"
                "<b>Description:</b> " + str(row.description) + "<br><br>"
            )

        # 5️⃣ Email message
        message = (
            "Hello,<br><br>"
            "An Expense Claim <b>" + doc.employee_name +
            "</b> has been submitted and requires your approval.<br><br>"

            "<b>Employee:</b> " + str(doc.employee_name) + "<br>"
            "<b>Department:</b> " + str(doc.department) + "<br>"
            "<b>Company:</b> " + str(doc.company) + "<br><br>"

            "<b>Expense Details:</b><br>"
            + expense_details +

            "<a href='" + doc.get_url() + "'>Click here to open Expense Claim</a><br><br>"
            "Thanks,<br>"
            "ERP System"
        )

        # 6️⃣ Send email (queue)
        frappe.sendmail(
            recipients=[approver_email],
            subject="Approval Required: Expense Claim " + doc.name,
            message=message
            # delayed=True
        )

        # 7️⃣ Success log
        frappe.log_error(
            "Expense Claim Mail SENT",
            "Mail sent to " + approver_email
        )

        return {"status": "success"}

    except Exception:
        frappe.log_error(frappe.get_traceback(), "Expense Claim Mail Error")
        return {"status": "error"}
    

@frappe.whitelist()
def approve_expense(expense_name):
    doc = frappe.get_doc("Expense Claim", expense_name)
    
    if doc.docstatus == 0:
        doc.flags.ignore_permissions = True
        
    if not doc.clearnace_date:
        doc.clearnace_date = nowdate()

    doc.approval_status = "Approved"
    doc.select_hodc = "Approved"
    doc.approved_by = frappe.session.user
    doc.approval_date = frappe.utils.nowdate()
    doc.save(ignore_permissions=True)
    
    frappe.db.commit()

    # Mail to employee
    frappe.sendmail(
        recipients=[doc.owner],
        subject=f"Expense Approved: {doc.name}",
        message=f"""
            Hello,<br><br>
            Your Expense Claim <b>{doc.name}</b> has been <b>APPROVED</b>.<br><br>
            Approved By: {frappe.session.user}<br>
            <a href="{doc.get_url()}">View Expense Claim</a><br><br>
            Thanks
        """
    )

    return {"status": "approved"}


@frappe.whitelist()
def reject_expense(expense_name, reason):
    doc = frappe.get_doc("Expense Claim", expense_name)

    doc.approval_status = "Rejected"
    doc.select_hodc = "Rejected"
    doc.rejection_reason = reason
    doc.save(ignore_permissions=True)
    doc.submit()

    # Mail to employee
    frappe.sendmail(
        recipients=[doc.owner],
        subject=f"Expense Rejected: {doc.name}",
        message=f"""
            Hello,<br><br>
            Your Expense Claim <b>{doc.name}</b> has been <b>REJECTED</b>.<br><br>
            Reason:<br>
            {reason}<br><br>
            <a href="{doc.get_url()}">View Expense Claim</a><br><br>
            Thanks
        """
    )

    return {"status": "rejected"}

def handle_item_on_status_change(doc, method):

    # 🟢 CASE 1: Approved → Item create
    if doc.approval_status == "Approved":

        # Agar item pehle se bana hai to kuch mat karo
        if frappe.db.exists("Item", {"item_code": doc.name}):
            return

        item = frappe.new_doc("Item")
        item.item_code = doc.name
        item.item_name = f"Expense - {doc.name}"
        item.item_group = "Expenses"
        item.is_stock_item = 0
        item.stock_uom = "Nos"

        item.insert(ignore_permissions=True)

        frappe.db.set_value(
            "Expense Claim",
            doc.name,
            "item",
            item.name
        )

    # 🔴 CASE 2: Rejected → Item delete
    elif doc.approval_status == "Rejected":

        if doc.item:
            frappe.delete_doc("Item", doc.item, force=1)
            frappe.db.set_value(
                "Expense Claim",
                doc.name,
                "item",
                None
            )
