"""Everything PG360 posts may say, copied from PG360-Client-Overview.pdf and PG360-Security.pdf.

The AI only ever sees one of these topics at a time, so it cannot claim a feature PG360 does not have.
Roadmap items keep their exact status from the PDF ("Coming soon", "Planned", "In development").
"""

WEBSITE = "https://pg360.software/"
PHONE = "+91 63839 49850"
EMAIL = "pg360software@gmail.com"
TAGLINE = "Run your PG like a five-star property."

# kind: feature | security | update (roadmap / why PG360 / devices)
TOPICS: list[dict] = [
    # --- Admin panel, available today ---
    {"id": "properties", "kind": "feature", "title": "Properties, Rooms & Beds", "facts": [
        "Multiple properties with a one-tap property switcher",
        "Floors, rooms, bed-level allocation and live occupancy",
        "Room types and flexible pricing (rate cards)",
        "WiFi master: manage networks and assign them to rooms",
    ]},
    {"id": "tenants", "kind": "feature", "title": "Tenants & Records", "facts": [
        "Fast onboarding with check-in photo and ID capture",
        "Automatic registration number (for example GVR-0001)",
        "Full resident profile with stay timeline",
        "Police-style printable record for verification",
        "Vacated Master: a searchable archive of past residents",
    ]},
    {"id": "payments", "kind": "feature", "title": "Rent & Payments", "facts": [
        "Record payments by cash, UPI or bank",
        "Your UPI QR and bank details on the bill",
        "Tenants submit payment proof and you verify it",
        "Pro-rata first month, joining fees and deposits",
        "Checkout settlement and HRA rent receipts",
    ]},
    {"id": "calendar", "kind": "feature", "title": "Rent Calendar & Reminders", "facts": [
        "Per-tenant calendar showing days and months staying",
        "Clear due date and next collection date",
        "Month-by-month paid / overdue view",
        "Whole-PG collections calendar with dashboard reminders",
    ]},
    {"id": "reports", "kind": "feature", "title": "Money & Reports", "facts": [
        "Expense tracking by category",
        "Profit & Loss and collection reports",
        "Occupancy and revenue at a glance",
    ]},
    {"id": "people", "kind": "feature", "title": "People & Services", "facts": [
        "Staff management",
        "Complaints and maintenance tracking",
        "Food menu with opt-out handling",
        "Bookings and enquiries",
    ]},
    {"id": "devices", "kind": "feature", "title": "One app, every screen", "facts": [
        "Web app with nothing to install",
        "Android app (APK) for on-the-go management",
        "Windows app (EXE / MSI) for the front desk",
        "Same login, same data, instantly in sync",
        "Print or save-as-PDF records on any device",
    ]},
    # --- Security & privacy, in place today ---
    {"id": "india", "kind": "security", "title": "Your data stays in India", "facts": [
        "All records, ID documents and photos are stored and processed in the Mumbai region (AWS ap-south-1)",
        "Your data never leaves the country",
    ]},
    {"id": "encryption", "kind": "security", "title": "Encrypted everywhere", "facts": [
        "Encrypted in transit with HTTPS/TLS on every request",
        "Encrypted at rest with AES-256",
        "Data is unreadable if storage media is ever accessed directly",
    ]},
    {"id": "isolation", "kind": "security", "title": "Strict per-PG isolation", "facts": [
        "Database-level Row-Level Security: one PG owner cannot read another PG's data",
        "Residents can see only their own bill, never anyone else's",
    ]},
    {"id": "ids", "kind": "security", "title": "Private ID documents", "facts": [
        "Aadhaar / ID images and signatures are stored privately, never on public links",
        "They open only through secure, short-lived (expiring) links",
        "A leaked link stops working within minutes",
    ]},
    {"id": "access", "kind": "security", "title": "Access control & audit trail", "facts": [
        "You decide exactly what each staff member can view, edit or delete",
        "Every action (who added, edited or deleted what) is recorded in an activity log",
    ]},
    {"id": "logins", "kind": "security", "title": "Secure logins", "facts": [
        "Passwords are hashed with bank-grade algorithms and never stored in readable form",
        "Minimum 8 characters",
        "Two-factor authentication supported",
    ]},
    {"id": "hosting", "kind": "security", "title": "Enterprise-grade hosting", "facts": [
        "Runs on Supabase (Postgres), which is SOC 2 Type II certified, over Amazon Web Services",
        "Vercel's global edge network with built-in protection against common DDoS attacks",
    ]},
    {"id": "web_attacks", "kind": "security", "title": "Protected from common web attacks", "facts": [
        "All data access is fully parameterized, closing off SQL injection",
        "Security headers (HSTS, anti-clickjacking, MIME-sniffing protection) on every page",
    ]},
    {"id": "ownership", "kind": "security", "title": "You own your data", "facts": [
        "Your records belong to you",
        "Export or request deletion at any time",
        "We never sell your data or share it with third parties for marketing",
    ]},
    {"id": "backups", "kind": "security", "title": "Backups & recovery", "facts": [
        "Managed, replicated infrastructure",
        "Automated backups on production plans, so your data is protected against loss",
    ]},
    # --- Client / product updates ---
    {"id": "why", "kind": "update", "title": "Why owners choose PG360", "facts": [
        "Never miss rent: due dates and reminders built in",
        "Audit-ready records for police and compliance",
        "Multi-property from a single login",
        "Your branding: a tailored edition per client",
        "Clear P&L: know your numbers monthly",
        "India-first: pricing, pro-rata, HRA receipts",
    ]},
    {"id": "tailored", "kind": "update", "title": "Tailored for you", "facts": [
        "Custom, branded editions of PG360 on your own subdomain",
        "Your name, your menu, your workflow",
        "No separate app to maintain",
    ]},
    {"id": "whatsapp", "kind": "update", "status": "Coming soon", "title": "Automated WhatsApp & SMS reminders", "facts": [
        "Rent-due nudges sent to residents automatically on their due date",
        "Fewer follow-ups for the owner",
    ]},
    {"id": "paynow", "kind": "update", "status": "Coming soon", "title": "Online \"Pay Now\" for residents", "facts": [
        "Tenants pay via UPI link or QR",
        "Payments reconcile automatically against their bill",
    ]},
    {"id": "invoices", "kind": "update", "status": "Planned", "title": "Recurring invoices & auto-receipts", "facts": [
        "Set monthly or yearly billing once",
        "Receipts and reminders go out on schedule",
    ]},
    {"id": "analytics", "kind": "update", "status": "Planned", "title": "Advanced analytics & forecasting", "facts": [
        "Occupancy trends and revenue forecasting",
        "Per-property comparison dashboards",
    ]},
    {"id": "kyc", "kind": "update", "status": "Planned", "title": "KYC document vault", "facts": [
        "Multiple documents per resident with verification status",
        "All stored privately in India",
    ]},
    {"id": "agreements", "kind": "update", "status": "Planned", "title": "Reviews, visitors & digital agreements", "facts": [
        "Resident feedback and a visitor register",
        "E-signed rental agreements",
    ]},
    {"id": "attendance", "kind": "update", "status": "In development", "title": "Attendance Panel: presence & safety", "facts": [
        "Staff check-in / check-out via QR or selfie, with shifts, late and absent tracking",
        "Resident gate entry / exit register, visitor log with photo and time, night-stay / out-pass tracking",
        "Daily attendance dashboard, absentee and unusual-time alerts, exportable monthly reports",
        "Scope and capture method (QR / biometric) can be tailored to each property",
    ]},
]

BY_ID = {t["id"]: t for t in TOPICS}


def topics_of(kind: str) -> list[dict]:
    return [t for t in TOPICS if t["kind"] == kind]
