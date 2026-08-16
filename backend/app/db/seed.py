"""
Database seeder — populates PostgreSQL with:
1. Procedural guides (8 common legal actions)
2. Document templates (rental agreement, affidavit, POA, nikah deed)
3. Core Pakistani statutes metadata (for offline cache)

Run: python -m app.db.seed
"""

import asyncio
import logging
from app.db.session import AsyncSessionLocal, init_db
from app.db import crud

logger = logging.getLogger(__name__)

# ── Procedural Guides ──────────────────────────────────────────────────────────

PROCEDURAL_GUIDES = [
    {
        "action_type": "file_fir",
        "title_en": "How to File an FIR (First Information Report)",
        "title_ur": "ایف آئی آر کیسے درج کروائیں",
        "description_en": "Step-by-step guide to filing an FIR under Section 154 CrPC 1898",
        "category": "Criminal",
        "steps": [
            {
                "step": 1,
                "title": "Visit the Police Station",
                "description": "Go to the police station in whose jurisdiction the crime occurred. "
                               "Under Section 154 CrPC, the officer-in-charge MUST register your FIR.",
                "required_docs": ["CNIC (National Identity Card)", "Details of the incident"],
            },
            {
                "step": 2,
                "title": "Provide Information to Police",
                "description": "Give a detailed oral or written account of the crime. "
                               "Include: time, date, place, description of accused (if known), "
                               "nature of offence.",
                "required_docs": ["Written complaint (recommended)", "Witnesses' contact info if any"],
            },
            {
                "step": 3,
                "title": "FIR Registration",
                "description": "The police must record your information in writing and read it back to you. "
                               "You must sign or put your thumb impression on the FIR. "
                               "You are entitled to a FREE copy of the FIR.",
                "required_docs": [],
            },
            {
                "step": 4,
                "title": "If Police Refuses",
                "description": "If the police refuses to register your FIR, you can: "
                               "(a) File a written complaint to the Superintendent of Police (SP), "
                               "(b) File a complaint directly with the Magistrate under Section 22-A CrPC, "
                               "(c) Contact the Pakistan Citizen Portal.",
                "required_docs": ["Written refusal evidence", "Written complaint"],
            },
            {
                "step": 5,
                "title": "Obtain FIR Copy",
                "description": "You are legally entitled to a free copy of the FIR under Section 154(2) CrPC. "
                               "Keep this copy safely — you will need it for court proceedings.",
                "required_docs": [],
            },
        ],
        "official_portals": [
            {
                "name": "Pakistan Citizen Portal",
                "url": "https://citizenportal.gov.pk",
                "description": "File complaints against police non-registration of FIR",
            },
            {
                "name": "Punjab Safe Cities Authority",
                "url": "https://psca.gop.pk",
                "description": "CCTV footage requests and crime reporting in Punjab",
            },
        ],
        "applicable_statute_ids": [],
    },
    {
        "action_type": "habeas_corpus",
        "title_en": "How to File a Habeas Corpus Petition",
        "title_ur": "حبس بے جا کی درخواست",
        "description_en": "Guide to filing a habeas corpus petition for unlawful detention",
        "category": "Constitutional",
        "steps": [
            {
                "step": 1,
                "title": "Determine Jurisdiction",
                "description": "Habeas corpus petitions are filed under Article 199 of the Constitution 1973 "
                               "in the High Court of the province where the detention is occurring. "
                               "The Supreme Court has jurisdiction under Article 184(3) in cases of national importance.",
                "required_docs": [],
            },
            {
                "step": 2,
                "title": "Engage a Lawyer",
                "description": "Although you can file pro se (without a lawyer), "
                               "habeas corpus requires technical legal knowledge. "
                               "Contact the High Court Bar Association for legal aid referrals.",
                "required_docs": [],
            },
            {
                "step": 3,
                "title": "Draft the Petition",
                "description": "The petition must include: "
                               "(a) Name and address of detainee, "
                               "(b) Authority detaining, "
                               "(c) Date and circumstances of detention, "
                               "(d) Grounds for alleging unlawful detention, "
                               "(e) Relief sought.",
                "required_docs": ["Affidavit of petitioner", "Any detention order (if available)"],
            },
            {
                "step": 4,
                "title": "File in High Court",
                "description": "File the petition in the Constitutional Jurisdiction of the relevant High Court. "
                               "Pay the nominal court fee. The court will hear it on an urgent basis.",
                "required_docs": ["Petition copies (3-5)", "Court fee receipt", "CNIC of petitioner"],
            },
            {
                "step": 5,
                "title": "Court Hearing",
                "description": "The court will issue notice to the detaining authority "
                               "who must produce the detainee and justify the detention. "
                               "If detention is unlawful, the court will order immediate release.",
                "required_docs": [],
            },
        ],
        "official_portals": [
            {
                "name": "Lahore High Court",
                "url": "https://lhc.gov.pk",
                "description": "Filing constitutional petitions in Punjab",
            },
            {
                "name": "Sindh High Court",
                "url": "https://shc.gov.pk",
                "description": "Filing constitutional petitions in Sindh",
            },
        ],
        "applicable_statute_ids": [],
    },
    {
        "action_type": "divorce_dmma",
        "title_en": "How to File for Divorce (Under DMMA 1939 / Muslim Family Laws)",
        "title_ur": "طلاق کا طریقہ کار",
        "description_en": "Step-by-step guide to divorce proceedings under Pakistani family law",
        "category": "Family",
        "steps": [
            {
                "step": 1,
                "title": "Understand Your Options",
                "description": "Under Pakistani law: "
                               "(a) Husband can pronounce Talaq (divorce), "
                               "(b) Wife can seek Khula (dissolution by returning mehr) under DMMA 1939, "
                               "(c) Wife can seek Faskh (judicial dissolution) on grounds under DMMA 1939, "
                               "(d) Mutual divorce (Mubarat) by agreement.",
                "required_docs": [],
            },
            {
                "step": 2,
                "title": "Talaq by Husband",
                "description": "Under Muslim Family Laws Ordinance 1961, Section 7: "
                               "After pronouncing Talaq, husband must within 90 days "
                               "send written notice to the Chairman Union Council AND wife. "
                               "Failure is a criminal offence.",
                "required_docs": ["Written Talaq notice", "Nikah Nama copy", "CNIC copies"],
            },
            {
                "step": 3,
                "title": "Union Council Reconciliation",
                "description": "Chairman of Union Council constitutes an Arbitration Council "
                               "within 30 days to attempt reconciliation. "
                               "If reconciliation fails after 90 days from notice, "
                               "Talaq becomes effective.",
                "required_docs": ["Arbitration Council notices"],
            },
            {
                "step": 4,
                "title": "For Khula (Wife's Dissolution)",
                "description": "Wife files suit in Family Court under DMMA 1939. "
                               "She offers to return the mehr amount. "
                               "Court considers grounds and pronounces dissolution.",
                "required_docs": ["Nikah Nama", "Mehr details", "CNIC", "Court application"],
            },
            {
                "step": 5,
                "title": "Registration",
                "description": "Register the divorce with the Union Council. "
                               "Obtain Divorce Certificate. "
                               "Update NADRA records for CNIC correction.",
                "required_docs": ["Divorce Certificate", "CNIC"],
            },
        ],
        "official_portals": [
            {
                "name": "NADRA",
                "url": "https://nadra.gov.pk",
                "description": "Update marital status on CNIC after divorce",
            },
        ],
        "applicable_statute_ids": [],
    },
    {
        "action_type": "property_transfer",
        "title_en": "How to Transfer Property Ownership",
        "title_ur": "جائیداد کی منتقلی",
        "description_en": "Guide to property transfer under Registration Act 1908 and Transfer of Property Act 1882",
        "category": "Property",
        "steps": [
            {
                "step": 1,
                "title": "Verify Property Ownership",
                "description": "Obtain Fard (ownership certificate) from the Revenue Department / Patwari. "
                               "Verify there are no encumbrances, litigation, or mortgages on the property.",
                "required_docs": ["Fard from Patwari", "Previous sale deed"],
            },
            {
                "step": 2,
                "title": "Calculate Stamp Duty",
                "description": "Calculate stamp duty payable on the sale deed. "
                               "Stamp duty rates vary by province (typically 3-6% of property value). "
                               "Capital Gains Tax may also apply.",
                "required_docs": ["Property valuation", "FBR rate list"],
            },
            {
                "step": 3,
                "title": "Draft Sale Deed",
                "description": "Draft the Sale Deed (Baiyanama) with complete property description, "
                               "buyer/seller details, price, and terms. "
                               "Both parties must be present with CNIC copies.",
                "required_docs": ["CNIC copies (buyer & seller)", "Property documents", "Witnesses"],
            },
            {
                "step": 4,
                "title": "Registration at Sub-Registrar Office",
                "description": "Present to Sub-Registrar's office under Registration Act 1908. "
                               "Both parties and witnesses sign before the Sub-Registrar. "
                               "Pay registration fee. Deed is stamped and recorded.",
                "required_docs": ["Sale deed (original + copies)", "Stamp paper", "CNICs", "Witnesses"],
            },
            {
                "step": 5,
                "title": "Update Revenue Records (Intiqal)",
                "description": "After registration, apply for Intiqal (transfer of revenue record) "
                               "at the local Revenue Office / Patwari. "
                               "This updates the official land record to the buyer's name.",
                "required_docs": ["Registered sale deed", "Application for Intiqal"],
            },
        ],
        "official_portals": [
            {
                "name": "Punjab Land Records Authority",
                "url": "https://plra.punjab.gov.pk",
                "description": "Punjab land records and property registration",
            },
            {
                "name": "FBR Property Valuation",
                "url": "https://fbr.gov.pk",
                "description": "Federal Board of Revenue property valuation rates",
            },
        ],
        "applicable_statute_ids": [],
    },
    {
        "action_type": "succession_certificate",
        "title_en": "How to Obtain a Succession Certificate",
        "title_ur": "وراثت کا سرٹیفکیٹ",
        "description_en": "Guide to obtaining succession certificate under CPC Section 372",
        "category": "Civil",
        "steps": [
            {
                "step": 1,
                "title": "Determine If You Need It",
                "description": "A Succession Certificate is required to: "
                               "claim a deceased person's bank deposits, "
                               "transfer securities/shares, collect debts owed to the deceased. "
                               "For immovable property (land/house), Letters of Administration are needed instead.",
                "required_docs": [],
            },
            {
                "step": 2,
                "title": "Prepare Documents",
                "description": "Gather: Death Certificate of deceased, "
                               "legal heirs' CNICs, Nikah Nama if claiming as spouse, "
                               "details of property/assets to be claimed.",
                "required_docs": ["Death Certificate (NADRA)", "CNICs of all heirs", "Family Registration Certificate"],
            },
            {
                "step": 3,
                "title": "File Petition in Civil Court",
                "description": "File a petition under Section 372 CPC in the Civil Court of the jurisdiction "
                               "where the deceased last resided or where the assets are located. "
                               "Pay court fee on the value of the assets.",
                "required_docs": ["Petition", "Death certificate", "Heir documents", "Court fee"],
            },
            {
                "step": 4,
                "title": "Court Process",
                "description": "Court publishes notice for objections. "
                               "After 45 days without valid objection, court issues the certificate. "
                               "If objected, a hearing is held.",
                "required_docs": [],
            },
        ],
        "official_portals": [
            {
                "name": "NADRA Death Certificate",
                "url": "https://nadra.gov.pk",
                "description": "Obtain death certificate from NADRA",
            },
        ],
        "applicable_statute_ids": [],
    },
    {
        "action_type": "consumer_complaint",
        "title_en": "How to File a Consumer Complaint",
        "title_ur": "صارف کی شکایت",
        "description_en": "Guide to filing consumer complaints under Consumer Protection Act 2019",
        "category": "Civil",
        "steps": [
            {
                "step": 1,
                "title": "Identify the Violation",
                "description": "Consumer Protection Act 2019 covers: defective goods, "
                               "deficient services, unfair trade practices, misleading advertising, "
                               "overpricing, and product safety violations.",
                "required_docs": [],
            },
            {
                "step": 2,
                "title": "Send Legal Notice",
                "description": "Send a written legal notice to the seller/company "
                               "demanding remedy within 15 days. "
                               "Keep proof of delivery (registered mail).",
                "required_docs": ["Purchase receipt", "Evidence of defect/issue", "Legal notice"],
            },
            {
                "step": 3,
                "title": "File with Consumer Court",
                "description": "File a complaint with the Consumer Protection Council "
                               "or Consumer Court in your province. "
                               "Attach all evidence: receipts, photos, correspondence.",
                "required_docs": ["Legal notice copy", "Receipts", "Evidence", "CNIC"],
            },
            {
                "step": 4,
                "title": "Court Hearing",
                "description": "Consumer courts must decide complaints within 90 days. "
                               "Remedies can include: refund, replacement, compensation, and fines against the seller.",
                "required_docs": [],
            },
        ],
        "official_portals": [
            {
                "name": "Pakistan Citizen Portal",
                "url": "https://citizenportal.gov.pk",
                "description": "File consumer complaints online",
            },
            {
                "name": "SECP Consumer Portal",
                "url": "https://secp.gov.pk",
                "description": "Complaints against financial service providers",
            },
        ],
        "applicable_statute_ids": [],
    },
    {
        "action_type": "bail_application",
        "title_en": "How to Apply for Bail",
        "title_ur": "ضمانت کی درخواست",
        "description_en": "Guide to bail applications under CrPC 1898",
        "category": "Criminal",
        "steps": [
            {
                "step": 1,
                "title": "Understand Bailable vs Non-Bailable",
                "description": "Under CrPC 1898: "
                               "Bailable offences: bail is a right, police can grant it. "
                               "Non-bailable offences (Section 497): bail is at court's discretion. "
                               "Check the First Schedule of CrPC for your offence's category.",
                "required_docs": [],
            },
            {
                "step": 2,
                "title": "Pre-Arrest Bail",
                "description": "If you fear arrest, apply for pre-arrest bail (anticipatory bail) "
                               "in the Sessions Court or High Court. "
                               "File immediately upon learning of potential arrest.",
                "required_docs": ["Bail application", "CNIC", "Surety details"],
            },
            {
                "step": 3,
                "title": "Post-Arrest Bail",
                "description": "After arrest, apply before: "
                               "(a) Magistrate (for bailable and some non-bailable), "
                               "(b) Sessions Court (for non-bailable offences), "
                               "(c) High Court (if Sessions Court refuses).",
                "required_docs": ["Copy of FIR", "Bail application", "Surety affidavit"],
            },
        ],
        "official_portals": [
            {
                "name": "Pakistan Citizen Portal",
                "url": "https://citizenportal.gov.pk",
                "description": "General citizen services and complaints",
            },
        ],
        "applicable_statute_ids": [],
    },
    {
        "action_type": "nikah_registration",
        "title_en": "How to Register a Nikah (Marriage)",
        "title_ur": "نکاح کی رجسٹریشن",
        "description_en": "Guide to nikah registration under Muslim Family Laws Ordinance 1961",
        "category": "Family",
        "steps": [
            {
                "step": 1,
                "title": "Nikah Ceremony",
                "description": "Nikah is conducted by a licensed Nikah Registrar (Nikah Khwan). "
                               "Minimum requirements: Ijab (offer) and Qabool (acceptance), "
                               "presence of two male Muslim witnesses (Shahid), agreed Mehr (dower).",
                "required_docs": ["CNICs of both parties", "CNICs of witnesses", "Mehr amount agreed"],
            },
            {
                "step": 2,
                "title": "Nikah Nama Completion",
                "description": "Nikah Registrar completes the official Nikah Nama form. "
                               "Both parties and witnesses sign. "
                               "Mehr amount and any conditions must be recorded.",
                "required_docs": ["Official Nikah Nama form (from Union Council)"],
            },
            {
                "step": 3,
                "title": "Union Council Registration",
                "description": "Under Muslim Family Laws Ordinance 1961, "
                               "every marriage must be registered with the Union Council within 30 days. "
                               "Non-registration is punishable by fine.",
                "required_docs": ["Completed Nikah Nama", "CNICs", "Registration fee"],
            },
            {
                "step": 4,
                "title": "NADRA Marriage Certificate",
                "description": "After Union Council registration, apply to NADRA for "
                               "official Marriage Certificate (computerized). "
                               "Required for passport, visa, and official purposes.",
                "required_docs": ["Union Council registered Nikah Nama", "CNICs of both parties"],
            },
        ],
        "official_portals": [
            {
                "name": "NADRA",
                "url": "https://nadra.gov.pk",
                "description": "Obtain computerized marriage certificate",
            },
        ],
        "applicable_statute_ids": [],
    },
]


# ── Document Templates ─────────────────────────────────────────────────────────

DOCUMENT_TEMPLATES = [
    {
        "document_type": "rental_agreement",
        "title_en": "Rental Agreement (Tenancy Contract)",
        "title_ur": "کرایہ نامہ",
        "description": "Legally formatted rental agreement per Transfer of Property Act 1882 and provincial tenancy laws",
        "applicable_law": "Transfer of Property Act 1882, Stamp Act 1899",
        "stamp_duty_note": "Stamp duty as per provincial stamp duty schedule. Typically Rs. 200-500 for residential rental agreements.",
        "variables": [
            {"name": "landlord_name", "label": "Landlord Full Name", "type": "text", "required": True},
            {"name": "landlord_cnic", "label": "Landlord CNIC", "type": "text", "required": True},
            {"name": "landlord_father_name", "label": "Landlord Father's Name", "type": "text", "required": True},
            {"name": "landlord_address", "label": "Landlord Address", "type": "text", "required": True},
            {"name": "tenant_name", "label": "Tenant Full Name", "type": "text", "required": True},
            {"name": "tenant_cnic", "label": "Tenant CNIC", "type": "text", "required": True},
            {"name": "tenant_father_name", "label": "Tenant Father's Name", "type": "text", "required": True},
            {"name": "tenant_address", "label": "Tenant Address", "type": "text", "required": True},
            {"name": "property_address", "label": "Rented Property Address", "type": "text", "required": True},
            {"name": "property_description", "label": "Property Description (rooms, floor)", "type": "text", "required": True},
            {"name": "monthly_rent", "label": "Monthly Rent (Rs.)", "type": "number", "required": True},
            {"name": "monthly_rent_words", "label": "Monthly Rent in Words", "type": "text", "required": True},
            {"name": "security_deposit", "label": "Security Deposit (Rs.)", "type": "number", "required": True},
            {"name": "security_deposit_words", "label": "Security Deposit in Words", "type": "text", "required": True},
            {"name": "duration", "label": "Duration (e.g. 12 months)", "type": "text", "required": True},
            {"name": "start_date", "label": "Start Date", "type": "date", "required": True},
            {"name": "end_date", "label": "End Date", "type": "date", "required": True},
            {"name": "payment_day", "label": "Rent Due Day (e.g. 1st)", "type": "text", "required": True},
            {"name": "agreement_date", "label": "Agreement Date", "type": "date", "required": True},
            {"name": "stamp_value", "label": "Stamp Paper Value (Rs.)", "type": "text", "required": True, "placeholder": "200"},
        ],
        "interview_questions": [
            {"question": "What is the landlord's full name?", "variable": "landlord_name", "input_type": "text"},
            {"question": "What is the landlord's CNIC number? (Format: XXXXX-XXXXXXX-X)", "variable": "landlord_cnic", "input_type": "text"},
            {"question": "What is the landlord's father's name?", "variable": "landlord_father_name", "input_type": "text"},
            {"question": "What is the landlord's address?", "variable": "landlord_address", "input_type": "text"},
            {"question": "What is the tenant's full name?", "variable": "tenant_name", "input_type": "text"},
            {"question": "What is the tenant's CNIC number?", "variable": "tenant_cnic", "input_type": "text"},
            {"question": "What is the tenant's father's name?", "variable": "tenant_father_name", "input_type": "text"},
            {"question": "What is the complete address of the rented property?", "variable": "property_address", "input_type": "text"},
            {"question": "Describe the property (e.g. 3-bedroom house, 2nd floor apartment)", "variable": "property_description", "input_type": "text"},
            {"question": "What is the monthly rent amount (in numbers)?", "variable": "monthly_rent", "input_type": "number"},
            {"question": "Write the rent amount in words (e.g. Twenty Thousand)", "variable": "monthly_rent_words", "input_type": "text"},
            {"question": "What is the security deposit amount (in numbers)?", "variable": "security_deposit", "input_type": "number"},
            {"question": "Write the security deposit in words", "variable": "security_deposit_words", "input_type": "text"},
            {"question": "What is the rental duration? (e.g. 12 months, 1 year)", "variable": "duration", "input_type": "text"},
            {"question": "What is the start date of the rental?", "variable": "start_date", "input_type": "date"},
            {"question": "What is the end date of the rental?", "variable": "end_date", "input_type": "date"},
            {"question": "On which day of the month is rent due? (e.g. 1st, 5th)", "variable": "payment_day", "input_type": "text"},
        ],
        "latex_template": "",  # Will be auto-generated by DocumentFactory
    },
    {
        "document_type": "affidavit",
        "title_en": "Affidavit (Halafiya Bayan)",
        "title_ur": "حلفی بیان",
        "description": "Sworn affidavit for use before courts, government authorities, and official purposes",
        "applicable_law": "Qanun-e-Shahadat 1984, Oaths Act 1873",
        "stamp_duty_note": "Stamp duty: Rs. 50-200 depending on purpose",
        "variables": [
            {"name": "deponent_name", "label": "Deponent Full Name", "type": "text", "required": True},
            {"name": "father_name", "label": "Father's Name", "type": "text", "required": True},
            {"name": "age", "label": "Age", "type": "number", "required": True},
            {"name": "cnic", "label": "CNIC Number", "type": "text", "required": True},
            {"name": "address", "label": "Residential Address", "type": "text", "required": True},
            {"name": "affidavit_statements", "label": "Affidavit Statements", "type": "textarea", "required": True},
            {"name": "stamp_value", "label": "Stamp Paper Value (Rs.)", "type": "text", "required": True},
        ],
        "interview_questions": [
            {"question": "What is your full name?", "variable": "deponent_name", "input_type": "text"},
            {"question": "What is your father's name?", "variable": "father_name", "input_type": "text"},
            {"question": "What is your age?", "variable": "age", "input_type": "number"},
            {"question": "What is your CNIC number?", "variable": "cnic", "input_type": "text"},
            {"question": "What is your residential address?", "variable": "address", "input_type": "text"},
            {"question": "Write your affidavit statements (what you are declaring/swearing to):", "variable": "affidavit_statements", "input_type": "textarea"},
        ],
        "latex_template": "",
    },
    {
        "document_type": "power_of_attorney",
        "title_en": "Power of Attorney (Wakalatnama)",
        "title_ur": "وکالت نامہ",
        "description": "General or Special Power of Attorney authorizing another person to act on your behalf",
        "applicable_law": "Powers of Attorney Act 1882, Registration Act 1908",
        "stamp_duty_note": "General POA: Rs. 200 stamp duty. Must be registered if for property transactions.",
        "variables": [
            {"name": "poa_type", "label": "Type", "type": "select", "required": True, "options": ["General Power of Attorney", "Special Power of Attorney"]},
            {"name": "principal_name", "label": "Principal (Grantor) Name", "type": "text", "required": True},
            {"name": "principal_cnic", "label": "Principal CNIC", "type": "text", "required": True},
            {"name": "principal_father_name", "label": "Principal Father's Name", "type": "text", "required": True},
            {"name": "principal_address", "label": "Principal Address", "type": "text", "required": True},
            {"name": "attorney_name", "label": "Attorney (Agent) Name", "type": "text", "required": True},
            {"name": "attorney_cnic", "label": "Attorney CNIC", "type": "text", "required": True},
            {"name": "attorney_father_name", "label": "Attorney Father's Name", "type": "text", "required": True},
            {"name": "attorney_address", "label": "Attorney Address", "type": "text", "required": True},
            {"name": "powers_description", "label": "Powers Granted", "type": "textarea", "required": True},
            {"name": "validity_date", "label": "Valid Until Date", "type": "date", "required": True},
            {"name": "stamp_value", "label": "Stamp Paper Value (Rs.)", "type": "text", "required": True},
        ],
        "interview_questions": [
            {"question": "Is this a General or Special Power of Attorney?", "variable": "poa_type", "input_type": "select", "options": ["General Power of Attorney", "Special Power of Attorney"]},
            {"question": "What is your full name (the person granting power)?", "variable": "principal_name", "input_type": "text"},
            {"question": "What is your CNIC number?", "variable": "principal_cnic", "input_type": "text"},
            {"question": "What is the attorney's (agent's) full name?", "variable": "attorney_name", "input_type": "text"},
            {"question": "What is the attorney's CNIC?", "variable": "attorney_cnic", "input_type": "text"},
            {"question": "Describe the powers you are granting:", "variable": "powers_description", "input_type": "textarea"},
            {"question": "Until what date should this POA be valid?", "variable": "validity_date", "input_type": "date"},
        ],
        "latex_template": "",
    },
    {
        "document_type": "nikah_deed",
        "title_en": "Nikah Nama (Marriage Certificate)",
        "title_ur": "نکاح نامہ",
        "description": "Official Nikah Nama template per Muslim Family Laws Ordinance 1961",
        "applicable_law": "Muslim Family Laws Ordinance 1961",
        "stamp_duty_note": "Nominal stamp duty applies. Register with Union Council within 30 days.",
        "variables": [
            {"name": "groom_name", "label": "Groom Full Name", "type": "text", "required": True},
            {"name": "groom_father_name", "label": "Groom Father's Name", "type": "text", "required": True},
            {"name": "groom_cnic", "label": "Groom CNIC", "type": "text", "required": True},
            {"name": "groom_age", "label": "Groom Age", "type": "number", "required": True},
            {"name": "bride_name", "label": "Bride Full Name", "type": "text", "required": True},
            {"name": "bride_father_name", "label": "Bride Father's Name", "type": "text", "required": True},
            {"name": "bride_cnic", "label": "Bride CNIC", "type": "text", "required": True},
            {"name": "bride_age", "label": "Bride Age", "type": "number", "required": True},
            {"name": "mehr_amount", "label": "Mehr (Dower) Amount (Rs.)", "type": "number", "required": True},
            {"name": "mehr_mode", "label": "Mode of Mehr Payment", "type": "text", "required": True, "placeholder": "Prompt / Deferred"},
            {"name": "nikah_date", "label": "Date of Nikah", "type": "date", "required": True},
            {"name": "registrar_license", "label": "Nikah Registrar License No.", "type": "text", "required": True},
            {"name": "special_conditions", "label": "Special Conditions (if any)", "type": "textarea", "required": False},
            {"name": "stamp_value", "label": "Stamp Paper Value (Rs.)", "type": "text", "required": True},
        ],
        "interview_questions": [
            {"question": "What is the groom's full name?", "variable": "groom_name", "input_type": "text"},
            {"question": "What is the groom's father's name?", "variable": "groom_father_name", "input_type": "text"},
            {"question": "What is the groom's CNIC?", "variable": "groom_cnic", "input_type": "text"},
            {"question": "What is the groom's age?", "variable": "groom_age", "input_type": "number"},
            {"question": "What is the bride's full name?", "variable": "bride_name", "input_type": "text"},
            {"question": "What is the bride's father's name?", "variable": "bride_father_name", "input_type": "text"},
            {"question": "What is the bride's CNIC?", "variable": "bride_cnic", "input_type": "text"},
            {"question": "What is the bride's age?", "variable": "bride_age", "input_type": "number"},
            {"question": "What is the Mehr (dower) amount in Rs.?", "variable": "mehr_amount", "input_type": "number"},
            {"question": "How will the Mehr be paid? (Prompt/Deferred/Both)", "variable": "mehr_mode", "input_type": "text"},
            {"question": "What is the date of the Nikah?", "variable": "nikah_date", "input_type": "date"},
            {"question": "What is the Nikah Registrar's license number?", "variable": "registrar_license", "input_type": "text"},
        ],
        "latex_template": "",
    },
]


async def seed_database() -> None:
    """Seed all procedural guides and document templates."""
    async with AsyncSessionLocal() as db:
        logger.info("Seeding procedural guides...")
        for guide_data in PROCEDURAL_GUIDES:
            existing = await crud.get_procedure_by_type(db, guide_data["action_type"])
            if not existing:
                await crud.create_procedure(db, **guide_data)
                logger.info("Created procedural guide: %s", guide_data["action_type"])
            else:
                logger.info("Guide already exists: %s", guide_data["action_type"])

        logger.info("Seeding document templates...")
        for template_data in DOCUMENT_TEMPLATES:
            existing = await crud.get_document_template(db, template_data["document_type"])
            if not existing:
                await crud.create_document_template(db, **template_data)
                logger.info("Created template: %s", template_data["document_type"])
            else:
                logger.info("Template already exists: %s", template_data["document_type"])

    logger.info("Database seeding complete.")


if __name__ == "__main__":
    import logging
    logging.basicConfig(level=logging.INFO)
    asyncio.run(seed_database())
