# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class ExpenseClaim(Document):
	pass	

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

    doc.approval_status = "Approved"
    doc.approved_by = frappe.session.user
    doc.approval_date = frappe.utils.nowdate()
    doc.save(ignore_permissions=True)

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
    doc.rejection_reason = reason
    doc.save(ignore_permissions=True)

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