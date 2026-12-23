"""Vendor settings for the generated Gorelo tools (read by generated.py)."""
# Never returned by any tool: cost rates, custom field values, attachment / public / remote links and their access tokens.
DROP_PATTERN = (
    r"cost|margin|markup|buyprice|purchaseprice|payrate|hourlyrate|laborrate|billrate|billingrate|technicianrate|wage|salary|"
    r"customfield|custom_field|customproperties|customattributes|customdata|userdefined|extendedproperties|"
    r"remote|token|signature|url$|uri$|link$|href|password|passwd|secret|credential|hash|cookie|connectionstring|privatekey|webhook"
)
UNTESTED = True
PAGING_PARAMS = (("page_size", "cursor"),)

_RECOVERABLE = "Soft delete: the record is deactivated, not removed, and can be recovered in the Gorelo app."
_NOT_RECOVERABLE = "Cannot be undone through this API."
EFFECTS = {
    "gorelo_delete_v1_assets_custom_custom_asset_id": _RECOVERABLE,
    "gorelo_delete_v1_assets_agents_agent_asset_id": "Uninstalls the RMM agent from the device and deactivates the asset; the uninstall cannot be undone.",
    "gorelo_delete_v1_assets_types_asset_type_id": "Deletes the asset type; " + _NOT_RECOVERABLE,
    "gorelo_delete_v1_uptime_uptime_id": "Deactivates the check and cancels its monitoring schedule; " + _NOT_RECOVERABLE,
    "gorelo_delete_v1_time_entries_time_entry_id": "Deletes an open time entry; " + _NOT_RECOVERABLE,
    "gorelo_delete_v1_product_charges_product_charge_id": "Removes the charge from its ticket or task; " + _NOT_RECOVERABLE,
    "gorelo_delete_v1_contracts_contract_id": "Deletes the contract (service lines and locations are kept); can be recovered in the Gorelo app.",
    "gorelo_delete_v1_invoices_invoice_id": "Deletes a draft invoice or voids a sent one, depending on its status; " + _NOT_RECOVERABLE,
    "gorelo_delete_v1_payments_payment_id": "Deletes the payment and may reopen the invoice it settled; " + _NOT_RECOVERABLE,
    "gorelo_delete_v1_items_item_id": "Deletes the catalog item; " + _NOT_RECOVERABLE,
    "gorelo_delete_v1_clients_client_id": _RECOVERABLE,
    "gorelo_delete_v1_clients_client_id_locations_location_id": _RECOVERABLE,
    "gorelo_delete_v1_clients_client_id_domains_domain_id": _RECOVERABLE + " Inbound email from the domain stops matching the client.",
    "gorelo_delete_v1_contacts_contact_id": _RECOVERABLE,
    "gorelo_post_v1_documents_document_id_versions_version_id_restore": "Makes an earlier version the current one; the document can be restored to another version afterwards.",
    "gorelo_delete_v1_api_keys_api_key_id": "Revokes the API key at once; it cannot be restored.",
    "gorelo_delete_v1_projects_project_id": "Deletes the project and all its tasks. " + _RECOVERABLE,
    "gorelo_delete_v1_projects_project_id_sections_section_id": "Deletes the section and every task in it; " + _NOT_RECOVERABLE,
    "gorelo_delete_v1_projects_project_id_comments_comment_id": _RECOVERABLE,
    "gorelo_delete_v1_projects_project_id_tasks_task_id": _RECOVERABLE,
    "gorelo_delete_v1_projects_project_id_tasks_task_id_comme_f0536f": _RECOVERABLE,
    "gorelo_delete_v1_tickets_ticket_id": "Deletes the ticket and its time entries. Soft delete: recoverable from the Recycle Bin in the Gorelo app.",
    "gorelo_delete_v1_tickets_ticket_id_comments_comment_id": _RECOVERABLE,
    "gorelo_delete_v1_documents_document_id_related_items_rel_6ea35f": "Removes the link only; neither record is deleted. The link can be added again.",
    # restricted reads: what comes back
    "gorelo_get_v1_scripts": "Returns the script catalog (names and metadata, no source).",
    "gorelo_get_v1_scripts_script_id": "Returns the script's source code.",
    "gorelo_get_v1_time_entries": "Returns time entries with technician, hours and notes.",
    "gorelo_get_v1_time_entries_time_entry_id": "Returns a time entry with technician, hours and notes.",
    "gorelo_get_v1_invoices": "Returns invoices with client, amounts and status.",
    "gorelo_get_v1_invoices_invoice_id": "Returns an invoice with its line items and attachments' names.",
    "gorelo_get_v1_api_keys": "Returns API key records (names, scopes, dates); key values are never returned.",
    "gorelo_get_v1_documents_document_id": "Returns the document body and attachment names.",
    "gorelo_get_v1_documents_document_id_versions": "Returns the version history of a document.",
    "gorelo_get_v1_documents_document_id_versions_version_id": "Returns an old version's body and attachments.",
    "gorelo_get_v1_documents_document_id_related_items": "Returns the records a document is linked to, including passwords by reference only.",
    "gorelo_get_v1_documents_structured": "Returns structured document templates.",
    "gorelo_get_v1_documents_structured_structured_document_id": "Returns a structured document with its fields.",
    "gorelo_get_v1_documents_structured_structured_document_i_a8dea4": "Returns submissions with the answers given, which may be personal or confidential.",
    "gorelo_get_v1_documents_structured_structured_document_i_304941": "Returns one submission with its answers and attachments, which may be personal or confidential.",
    "gorelo_get_v1_forms_form_id_responses": "Returns submitted form answers, which may be personal or confidential.",
    "gorelo_get_v1_projects_project_id_comments": "Returns project comments, including private ones.",
    "gorelo_get_v1_projects_project_id_comments_comment_id": "Returns one project comment, including private ones.",
    "gorelo_get_v1_projects_project_id_tasks_task_id_comments": "Returns task comments, including private ones and approvals.",
    "gorelo_get_v1_projects_project_id_tasks_task_id_comments_18a0a3": "Returns one task comment in full, including private ones.",
    "gorelo_get_v1_tickets_ticket_id_comments_comment_id": "Returns one ticket comment in full, including private ones.",
    "gorelo_get_v1_tickets_ticket_id_comments": "Returns ticket comments, including private ones and approvals.",
}
