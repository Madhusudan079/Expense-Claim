// Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
// For license information, please see license.txt

frappe.ui.form.on('Expense Claim', {
    refresh: function(frm) {
        // 1️⃣ Lock fields for the owner
        if (!frm.is_new() && frm.doc.owner === frappe.session.user) {
            let locked_fields = [
                'employee_name',
                'department',
                'company',
                'expense_date',
                'posting_date',
                'clearnace_date',
                'table_kndx' // child table
            ];

            locked_fields.forEach(field => {
                frm.set_df_property(field, 'read_only', 1);
            });
        }

        // 2️⃣ Add Approve/Reject buttons for approver
        if (
            frm.doc.expenses_approver === frappe.session.user &&
            frm.doc.approval_status === "Draft"
        ) {
            // Approve Button
            frm.add_custom_button(__('Approved'), function () {
                frappe.call({
                    method: "education.education.doctype.expense_claim.expense_claim.approve_expense",
                    args: {
                        expense_name: frm.doc.name
                    },
                    callback() {
                        frappe.show_alert({
                            message: __('Expense approved & mail sent'),
                            indicator: 'green'
                        }, 5);
                        frm.reload_doc();
                    }
                });
            }, __("Actions"));

            // Reject Button
            frm.add_custom_button(__('Reject'), function () {
                frappe.prompt(
                    [
                        {
                            fieldname: "reason",
                            label: "Rejection Reason",
                            fieldtype: "Small Text",
                            reqd: 1
                        }
                    ],
                    function (data) {
                        frappe.call({
                            method: "education.education.doctype.expense_claim.expense_claim.reject_expense",
                            args: {
                                expense_name: frm.doc.name,
                                reason: data.reason
                            },
                            callback() {
                                frappe.show_alert({
                                    message: __('Expense rejected & mail sent'),
                                    indicator: 'orange'
                                }, 5);
                                frm.reload_doc();
                            }
                        });
                    },
                    "Reject Expense"
                );
            }, __("Actions"));
        }

        // 3️⃣ Calculate payable_amount
        let total = 0;
        (frm.doc.table_kndx || []).forEach(row => {
            total += row.amount || 0;
        });
        frm.set_value('payable_amount', total);
    },

    from_employee: function(frm) {
        if (frm.doc.from_employee) {
            frappe.db.get_value(
                'Employee',
                frm.doc.from_employee,
                ['employee_name', 'department', 'expense_approver'],
                function(r) {
                    if (r) {
                        frm.set_value('employee_name', r.employee_name);
                        frm.set_value('department', r.department);
                        frm.set_value('expenses_approver', r.expense_approver);
                    }
                }
            );
        } else {
            frm.set_value('employee_name', '');
            frm.set_value('department', '');
            frm.set_value('expense_approver', '');
        }
    },

    company: function(frm) {
        if (!frm.doc.company) {
            frm.set_value('company_gstin', '');
            frm.set_value('payable_account', '');
            frm.set_value('cost_center', '');
            return;
        }

        // Fetch GSTIN
        frappe.db.get_value('Company', frm.doc.company, 'gstin').then(r => {
            if (r.message?.gstin) {
                frm.set_value('company_gstin', r.message.gstin);
            }
        });

        // Fetch Default Payable Account
        frappe.db.get_value('Company', frm.doc.company, 'default_payable_account').then(r => {
            if (r.message?.default_payable_account) {
                frm.set_value('payable_account', r.message.default_payable_account);
            }
        });

        // Fetch Default Cost Center
        frappe.db.get_value('Company', frm.doc.company, 'cost_center').then(r => {
            if (r.message?.cost_center) {
                frm.set_value('cost_center', r.message.cost_center);
            }
        });
    },

    after_save: function(frm) {
        frappe.call({
            method: "education.education.doctype.expense_claim.expense_claim.send_expense_mail",
            args: {
                expense_name: frm.doc.name
            },
            callback: function(r) {
                if (r.message && r.message.status === "success") {
                    frappe.show_alert({
                        message: __('Expense created & mail sent successfully'),
                        indicator: 'green'
                    }, 5);
                } else {
                    frappe.show_alert({
                        message: __('Expense created but mail not sent'),
                        indicator: 'orange'
                    }, 5);
                }
            }
        });
    }
});