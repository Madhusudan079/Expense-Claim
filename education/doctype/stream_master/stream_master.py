# Copyright (c) 2025, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

# import frappe


import frappe
from frappe.model.document import Document

class StreamMaster(Document):
    def validate(self):
        if not self.stream_name:
            return

        if frappe.db.exists(
            "Stream Master",
            {
                "stream_name": self.stream_name,
                "name": ["!=", self.name]
            }
        ):
            frappe.throw("Stream Name already exists")



