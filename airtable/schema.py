"""Airtable field name constants for the Leads table."""

# Identity
BUSINESS_NAME = "Business Name"
CONTACT_NAME = "Contact Name"
EMAIL = "Email"
PHONE = "Phone"
WEBSITE = "Website"

# Profile
CATEGORY = "Category"
CITY = "City"
RATING = "Rating"
REVIEW_COUNT = "Review Count"

# Campaign
CAMPAIGN_ID = "Campaign ID"
FIT_SCORE = "Fit Score"
RECOMMENDED_ANGLE = "Recommended Angle"
PAIN_POINTS = "Pain Points"
PERSONALIZATION_HOOK = "Personalization Hook"

# Status
STATUS = "Status"
STATUS_OPTIONS = ["Scraped", "Enriched", "Queued", "Sent", "Opened", "Replied", "Booked", "Unsubscribed"]

# Send tracking
EMAIL_SENT_DATE = "Email Sent Date"
SUBJECT_USED = "Subject Used"
OPEN_COUNT = "Open Count"
LAST_OPENED_AT = "Last Opened At"

# Reply
REPLY_RECEIVED = "Reply Received"
REPLY_INTENT = "Reply Intent"
REPLIED_AT = "Replied At"
SUGGESTED_RESPONSE = "Suggested Response"

# Follow-ups
FOLLOW_UP_1_SENT = "Follow-up 1 Sent"
FOLLOW_UP_2_SENT = "Follow-up 2 Sent"

# Meta
NOTES = "Notes"


def lead_to_airtable(lead: dict) -> dict:
    """Convert a local lead dict to Airtable field dict."""
    status_raw = lead.get("status", "scraped").capitalize()
    status = status_raw if status_raw in STATUS_OPTIONS else "Scraped"

    pain_points = lead.get("pain_points", [])
    pain_text = "\n".join(f"• {p}" for p in pain_points) if pain_points else ""

    fields: dict = {
        BUSINESS_NAME: lead.get("name", ""),
        CONTACT_NAME: lead.get("contact_name", ""),
        EMAIL: lead.get("contact_email", lead.get("email", "")),
        PHONE: lead.get("phone", ""),
        WEBSITE: lead.get("website", ""),
        CATEGORY: lead.get("category", ""),
        CITY: lead.get("city", ""),
        RATING: lead.get("rating"),
        REVIEW_COUNT: lead.get("review_count"),
        CAMPAIGN_ID: lead.get("campaign_id", ""),
        FIT_SCORE: lead.get("fit_score"),
        RECOMMENDED_ANGLE: lead.get("recommended_angle", ""),
        PAIN_POINTS: pain_text,
        PERSONALIZATION_HOOK: lead.get("personalization_hook", ""),
        STATUS: status,
        SUBJECT_USED: lead.get("subject_used", ""),
        OPEN_COUNT: lead.get("open_count", 0),
        REPLY_RECEIVED: bool(lead.get("replied_at")),
        REPLY_INTENT: lead.get("reply_intent", ""),
        SUGGESTED_RESPONSE: lead.get("suggested_response", ""),
        NOTES: lead.get("notes", ""),
    }

    # Date fields — only set if present
    if lead.get("sent_at"):
        fields[EMAIL_SENT_DATE] = lead["sent_at"][:10]
    if lead.get("last_opened_at"):
        fields[LAST_OPENED_AT] = lead["last_opened_at"]
    if lead.get("replied_at"):
        fields[REPLIED_AT] = lead["replied_at"]
    if lead.get("follow_up_1_sent"):
        fields[FOLLOW_UP_1_SENT] = lead["follow_up_1_sent"][:10]
    if lead.get("follow_up_2_sent"):
        fields[FOLLOW_UP_2_SENT] = lead["follow_up_2_sent"][:10]

    # Remove None values — Airtable API rejects them for typed fields
    return {k: v for k, v in fields.items() if v is not None}
