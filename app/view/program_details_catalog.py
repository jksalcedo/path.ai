"""Program-specific curriculum, licensure, career, and cluster visual metadata (View layer)."""

import re

import flet as ft

# Cluster visual icons & subtitle accents matched by normalized cluster name keywords
CLUSTER_VISUALS: list[tuple[tuple[str, ...], str, str]] = [
    (("comput", "information", "it", "ict"), ft.Icons.CODE, "Software, Systems & Digital Innovation"),
    (("engineer", "architect", "technol"), ft.Icons.ENGINEERING, "Design, Infrastructure & Applied Sciences"),
    (("health", "med", "nurs", "allied"), ft.Icons.LOCAL_HOSPITAL_OUTLINED, "Clinical Care & Public Health Practice"),
    (("educ", "teach", "pedagog"), ft.Icons.MENU_BOOK_OUTLINED, "Instruction, Curriculum & Learner Development"),
    (("business", "account", "manage", "entrepreneur", "commerce"), ft.Icons.BUSINESS_CENTER_OUTLINED, "Enterprise, Finance & Organizational Strategy"),
    (("hospitality", "tourism", "hotel", "culinary"), ft.Icons.RESTAURANT_OUTLINED, "Service Operations, Travel & Event Management"),
    (("agri", "fish", "forest", "environ"), ft.Icons.ECO_OUTLINED, "Sustainable Food Systems & Resource Stewardship"),
    (("criminol", "public safety", "security", "law"), ft.Icons.SHIELD_OUTLINED, "Law Enforcement, Forensics & Public Safety"),
    (("arts", "humanities", "social", "psych", "comm", "politi"), ft.Icons.PSYCHOLOGY_OUTLINED, "Human Behavior, Media & Civic Governance"),
    (("science", "math", "chem", "bio", "food"), ft.Icons.SCIENCE_OUTLINED, "Empirical Research, Laboratory & Quantitative Analysis"),
    (("maritime", "marine", "nautical"), ft.Icons.DIRECTIONS_BOAT_OUTLINED, "Seafaring Operations & Naval Engineering"),
]


# Detailed profiles for common Camarines Sur degree programs
PROGRAM_PROFILES: dict[str, dict] = {
    "bs in computer science": {
        "code": "BSCS",
        "duration": "4 Years (8 Semesters)",
        "licensure": "Non-Board (PhilNITS / Industry Certs)",
        "overview": (
            "Focuses on algorithmic problem-solving, software architecture, artificial intelligence, "
            "data structures, and theoretical computing foundations for building complex software systems."
        ),
        "careers": [
            "Software Engineer",
            "Machine Learning / AI Developer",
            "Systems Architect",
            "Data Scientist",
            "Security & Reverse Engineer",
        ],
        "competencies": [
            "Algorithm Design",
            "Full-Stack & Systems Coding",
            "Machine Learning",
            "Database Engineering",
        ],
    },
    "bs in information technology": {
        "code": "BSIT",
        "duration": "4 Years (8 Semesters)",
        "licensure": "Non-Board (Cisco / CompTIA / PhilNITS)",
        "overview": (
            "Emphasizes enterprise IT infrastructure, web and mobile application deployment, network administration, "
            "cloud services, and cybersecurity operations for organizations."
        ),
        "careers": [
            "Full-Stack Web/Mobile Developer",
            "Network & Cloud Administrator",
            "IT Support & Systems Analyst",
            "Cybersecurity Analyst",
        ],
        "competencies": [
            "Network Administration",
            "Web & Mobile Deployment",
            "IT Infrastructure",
            "Cybersecurity Hygiene",
        ],
    },
    "bs in information systems": {
        "code": "BSIS",
        "duration": "4 Years (8 Semesters)",
        "licensure": "Non-Board (SAP / Business Analytics)",
        "overview": (
            "Bridges business process management and enterprise software, training students to design ERP workflows, "
            "decision-support dashboards, and digital transformation strategies."
        ),
        "careers": [
            "Business Systems Analyst",
            "ERP Implementation Specialist",
            "IT Project Coordinator",
            "Data & BI Analyst",
        ],
        "competencies": [
            "Business Process Modeling",
            "Enterprise Systems",
            "Requirements Analysis",
            "Data Analytics",
        ],
    },
    "bs in civil engineering": {
        "code": "BSCE",
        "duration": "4 Years (CHED Revised)",
        "licensure": "PRC Civil Engineer Licensure Exam",
        "overview": (
            "Covers structural analysis, geotechnical engineering, hydraulics, transportation systems, and construction "
            "project management for resilient public and private infrastructure."
        ),
        "careers": [
            "Structural / Site Civil Engineer",
            "DPWH / Municipal Infrastructure Engineer",
            "Construction Project Manager",
            "Water Resources & Geotechnical Specialist",
        ],
        "competencies": [
            "Structural Analysis & CAD",
            "Surveying & Geotech",
            "Construction Estimation",
            "Hydraulics & Hydrology",
        ],
    },
    "bs in electrical engineering": {
        "code": "BSEE",
        "duration": "4 Years (CHED Revised)",
        "licensure": "PRC Registered Electrical Engineer (REE)",
        "overview": (
            "Trains students in power generation, transmission and distribution grids, industrial automation, "
            "renewable energy integration, and electrical system safety."
        ),
        "careers": [
            "Power Systems & Grid Engineer",
            "Plant & Facilities Electrical Engineer",
            "Renewable Energy Project Engineer",
            "Industrial Automation Specialist",
        ],
        "competencies": [
            "Circuit & Power Analysis",
            "Electrical Design & PEC",
            "Control Systems",
            "Energy Auditing",
        ],
    },
    "bs in electronics engineering": {
        "code": "BSECE",
        "duration": "4 Years (CHED Revised)",
        "licensure": "PRC Electronics Engineer (ECE)",
        "overview": (
            "Focuses on embedded microcontrollers, telecommunications networks, signal processing, "
            "semiconductor circuits, and wireless instrumentation systems."
        ),
        "careers": [
            "Embedded Systems & IoT Engineer",
            "Telecommunications Network Engineer",
            "Semiconductor / Test Engineer",
            "Broadcast & RF Systems Specialist",
        ],
        "competencies": [
            "Microcontrollers & PCB Design",
            "Telecoms & RF Systems",
            "Digital Signal Processing",
            "Electronic Instrumentation",
        ],
    },
    "bs in mechanical engineering": {
        "code": "BSME",
        "duration": "4 Years (CHED Revised)",
        "licensure": "PRC Mechanical Engineer Licensure",
        "overview": (
            "Studies thermodynamics, fluid mechanics, machine design, HVAC systems, manufacturing processes, "
            "and power plant operations."
        ),
        "careers": [
            "Plant & Manufacturing Engineer",
            "HVAC & Building Systems Designer",
            "CAD / Product Design Engineer",
            "Power Generation Operations Engineer",
        ],
        "competencies": [
            "Thermodynamics & Fluids",
            "3D CAD & Machine Design",
            "Industrial Maintenance",
            "Energy Conversion",
        ],
    },
    "bs in computer engineering": {
        "code": "BSCpE",
        "duration": "4 Years (CHED Revised)",
        "licensure": "Non-Board (ICpEP Certification)",
        "overview": (
            "Integrates digital hardware architecture, embedded firmware, computer networks, and operating systems "
            "to build smart devices and computing hardware."
        ),
        "careers": [
            "Embedded Firmware Developer",
            "Hardware & Robotics Engineer",
            "Network Infrastructure Engineer",
            "Systems Integration Specialist",
        ],
        "competencies": [
            "Digital Logic & Microprocessors",
            "Embedded C/C++",
            "Hardware-Software Co-Design",
            "Computer Networking",
        ],
    },
    "bs in architecture": {
        "code": "BSArch",
        "duration": "5 Years + 2-Yr Diversified Exp.",
        "licensure": "PRC Architect Licensure Exam (ALE)",
        "overview": (
            "Combines architectural design studios, tropical climate-responsive planning, building technology, "
            "urban design, and BIM documentation."
        ),
        "careers": [
            "Licensed Design Architect",
            "Urban & Environmental Planner",
            "BIM & Architectural Visualizer",
            "Heritage & Sustainable Building Consultant",
        ],
        "competencies": [
            "Architectural Design & BIM",
            "Tropical & Sustainable Design",
            "Building Utilities & Codes",
            "Spatial Visualization",
        ],
    },
    "bs in nursing": {
        "code": "BSN",
        "duration": "4 Years (Classroom + RLE)",
        "licensure": "PRC Philippine Nurse Licensure (PNLE)",
        "overview": (
            "Prepares clinically competent nurses through hospital Related Learning Experiences (RLE), "
            "community health nursing, maternal-child care, and emergency patient management."
        ),
        "careers": [
            "Hospital Clinical Staff Nurse",
            "Public / Rural Health Nurse",
            "Emergency & Critical Care Nurse",
            "Occupational & School Health Nurse",
        ],
        "competencies": [
            "Patient Assessment & Care",
            "Clinical Pharmacology",
            "Community Health Outreach",
            "Emergency Triage",
        ],
    },
    "bs in medical technology": {
        "code": "BSMT / MLS",
        "duration": "4 Years (Includes Clinical Internship)",
        "licensure": "PRC Medical Technologist Licensure",
        "overview": (
            "Trains diagnostic laboratory specialists in clinical chemistry, hematology, microbiology, "
            "blood banking, and molecular pathology."
        ),
        "careers": [
            "Clinical Laboratory Scientist",
            "Hospital Blood Bank Specialist",
            "Public Health Diagnostic Analyst",
            "Biomedical Research Technologist",
        ],
        "competencies": [
            "Clinical Microscopy & Hematology",
            "Diagnostic Microbiology",
            "Laboratory Quality Control",
            "Biosafety Protocols",
        ],
    },
    "bs in pharmacy": {
        "code": "BSPharm",
        "duration": "4 Years (Includes Practicum)",
        "licensure": "PRC Pharmacist Licensure Exam",
        "overview": (
            "Covers pharmaceutical chemistry, drug compounding, clinical pharmacotherapy, regulatory pharmacy, "
            "and patient medication counseling."
        ),
        "careers": [
            "Hospital / Clinical Pharmacist",
            "Community & Retail Pharmacist",
            "FDA Regulatory Affairs Officer",
            "Pharmaceutical QA/QC Analyst",
        ],
        "competencies": [
            "Pharmacotherapy & Dosing",
            "Drug Compounding",
            "Regulatory Compliance",
            "Patient Counseling",
        ],
    },
    "bs in accountancy": {
        "code": "BSA",
        "duration": "4 Years (Retention Policy Applies)",
        "licensure": "PRC Certified Public Accountant (CPALE)",
        "overview": (
            "Provides rigorous training in financial accounting, auditing, Philippine taxation, regulatory law, "
            "and management advisory services."
        ),
        "careers": [
            "Certified Public Accountant (CPA)",
            "External / Internal Auditor",
            "Corporate Tax & Finance Consultant",
            "Government COA State Auditor",
        ],
        "competencies": [
            "Financial Reporting (PFRS)",
            "Audit & Assurance",
            "Philippine Taxation",
            "Cost & Managerial Accounting",
        ],
    },
    "bs in business administration": {
        "code": "BSBA",
        "duration": "4 Years (8 Semesters)",
        "licensure": "Non-Board (Civil Service / Finance Certs)",
        "overview": (
            "Develops leadership across marketing strategy, financial management, human resource operations, "
            "and regional enterprise growth."
        ),
        "careers": [
            "Operations & Branch Manager",
            "Financial / Credit Analyst",
            "Marketing & Brand Strategist",
            "Human Resource Business Partner",
        ],
        "competencies": [
            "Strategic Management",
            "Financial & Market Analysis",
            "Organizational Leadership",
            "Business Communication",
        ],
    },
    "bs in hospitality management": {
        "code": "BSHM",
        "duration": "4 Years (Includes Practicum)",
        "licensure": "Non-Board (TESDA NC II / III Certs)",
        "overview": (
            "Prepares professionals for hotel operations, culinary production, food and beverage service, "
            "and resort guest experience management."
        ),
        "careers": [
            "Hotel & Resort Operations Supervisor",
            "Food & Beverage Manager",
            "Culinary & Kitchen Operations Lead",
            "Events & Banquets Coordinator",
        ],
        "competencies": [
            "Front Office & Housekeeping",
            "Culinary & Food Safety",
            "Guest Service Excellence",
            "Hospitality Cost Control",
        ],
    },
    "bs in tourism management": {
        "code": "BSTM",
        "duration": "4 Years (Includes Practicum)",
        "licensure": "Non-Board (DOT / IATA Credentials)",
        "overview": (
            "Focuses on sustainable destination development, tour operations, airline and travel systems, "
            "and eco-cultural tourism promotion in Bicol and beyond."
        ),
        "careers": [
            "Destination & Eco-Tourism Officer",
            "Travel & Tour Operations Specialist",
            "Airline / Airport Ground Operations",
            "MICE & Cultural Events Planner",
        ],
        "competencies": [
            "Tour Packaging & Guiding",
            "Sustainable Destination Planning",
            "Travel Reservation Systems",
            "Cross-Cultural Communication",
        ],
    },
    "bachelor of elementary education": {
        "code": "BEEd",
        "duration": "4 Years (Includes Teaching Internship)",
        "licensure": "PRC Licensure Exam for Teachers (LEPT)",
        "overview": (
            "Equips future generalist K–6 educators with child development pedagogy, literacy and numeracy instruction, "
            "and inclusive classroom management."
        ),
        "careers": [
            "DepEd Elementary School Teacher",
            "Reading & Literacy Specialist",
            "Instructional Materials Developer",
            "Early Childhood Program Coordinator",
        ],
        "competencies": [
            "Child-Centered Pedagogy",
            "Lesson & Assessment Design",
            "Inclusive Classroom Management",
            "Foundational Literacy & Numeracy",
        ],
    },
    "bachelor of secondary education": {
        "code": "BSEd",
        "duration": "4 Years (Includes Teaching Internship)",
        "licensure": "PRC Licensure Exam for Teachers (LEPT)",
        "overview": (
            "Prepares subject-specialist junior and senior high school teachers with deep content mastery, "
            "adolescent psychology, and outcomes-based assessment."
        ),
        "careers": [
            "DepEd Junior/Senior High School Teacher",
            "Subject Area Curriculum Coordinator",
            "Educational Assessment Specialist",
            "Academic Tutor & Review Lecturer",
        ],
        "competencies": [
            "Subject Matter Mastery",
            "Outcomes-Based Instruction",
            "Adolescent Learner Support",
            "Educational Technology",
        ],
    },
    "bs in criminology": {
        "code": "BSCrim",
        "duration": "4 Years (Includes Field Practicum)",
        "licensure": "PRC Criminologist Licensure (CLE)",
        "overview": (
            "Covers criminal law and jurisprudence, forensic science, crime detection and investigation, "
            "correctional administration, and community policing."
        ),
        "careers": [
            "PNP / BFP / BJMP Commissioned or Non-Com Officer",
            "Forensic & Crime Scene Investigator",
            "NBI / PDEA Intelligence Agent",
            "Corporate Security & Compliance Officer",
        ],
        "competencies": [
            "Criminal Investigation",
            "Forensic Instrumentation",
            "Criminal Law & Procedure",
            "Defensive Tactics & Ethics",
        ],
    },
    "bs in agriculture": {
        "code": "BSA (Agri)",
        "duration": "4 Years (Includes Field Thesis/Practicum)",
        "licensure": "PRC Agriculturist Licensure Exam (LEA)",
        "overview": (
            "Advances crop science, animal production, soil fertility, integrated pest management, "
            "and climate-resilient agribusiness suited for Camarines Sur's agricultural belt."
        ),
        "careers": [
            "Licensed Agriculturist / Extension Officer",
            "Agribusiness & Farm Operations Manager",
            "Crop Protection & Soil Specialist",
            "DA / LGU Agricultural Technologist",
        ],
        "competencies": [
            "Crop & Livestock Production",
            "Soil & Pest Management",
            "Agribusiness Value Chains",
            "Climate-Smart Farming",
        ],
    },
    "bs in psychology": {
        "code": "BS Psych",
        "duration": "4 Years (Includes Practicum)",
        "licensure": "PRC Psychometrician Licensure (BLEPP)",
        "overview": (
            "Studies human cognition, psychological assessment, abnormal and developmental psychology, "
            "and organizational behavior with pre-med or HR/clinical pathways."
        ),
        "careers": [
            "Licensed Psychometrician (RPm)",
            "HR Recruitment & Talent Specialist",
            "Guidance & Mental Health Advocate",
            "Pre-Medicine / Clinical Graduate Track",
        ],
        "competencies": [
            "Psychological Testing & Assessment",
            "Behavioral Research & Statistics",
            "Active Listening & Counseling Basics",
            "Organizational Behavior",
        ],
    },
}


def _normalize_title(title: str) -> str:
    cleaned = re.sub(r"\s+", " ", (title or "").strip().lower())
    cleaned = cleaned.replace("bachelor of science in ", "bs in ")
    cleaned = cleaned.replace("bachelor of arts in ", "ab in ")
    return cleaned


def _extract_major(title: str) -> str:
    match = re.search(r"\b(?:major in|specialization in|-)\s+(.+)$", title, flags=re.IGNORECASE)
    return match.group(1).strip() if match else ""


def _resolve_cluster_visual(college_name: str, degree_name: str) -> tuple[str, str]:
    haystack = f"{college_name} {degree_name}".lower()
    for keywords, icon_name, tagline in CLUSTER_VISUALS:
        if any(kw in haystack for kw in keywords):
            return icon_name, tagline
    return ft.Icons.SCHOOL_OUTLINED, "Undergraduate Academic Track"


def resolve_program_profile(degree: dict, college: dict, item: dict) -> dict:
    """Return unique, program-specific metadata for the details modal."""
    degree_name = degree.get("name", "Undergraduate Program")
    college_name = college.get("name", "Academic Cluster")
    norm = _normalize_title(degree_name)
    major = _extract_major(degree_name)

    # Strip major suffix to check base degree match (e.g., "bsed major in english" -> "bsed")
    base_norm = re.sub(r"\s*(?:major in|specialization in|-)\s+.+$", "", norm).strip()

    matched_profile = PROGRAM_PROFILES.get(norm) or PROGRAM_PROFILES.get(base_norm)
    if matched_profile is None:
        for key, prof in PROGRAM_PROFILES.items():
            if key in norm or norm in key:
                matched_profile = prof
                break

    icon_name, cluster_tagline = _resolve_cluster_visual(college_name, degree_name)

    if matched_profile is not None:
        code = degree.get("code") or matched_profile["code"]
        duration = degree.get("duration") or matched_profile["duration"]
        licensure = degree.get("licensure") or matched_profile["licensure"]
        overview = degree.get("description") or matched_profile["overview"]
        careers = list(degree.get("careers") or matched_profile["careers"])
        competencies = list(degree.get("skills") or matched_profile["competencies"])

        if major:
            overview = f"Specializes in {major}. {overview}"
            careers.insert(0, f"{major} Specialist / Educator")
            competencies.insert(0, f"{major} Specialization")
    else:
        # Synthesize tailored details from the degree's own title, cluster, and matched traits
        words = [w for w in re.findall(r"[A-Za-z]+", degree_name) if w.lower() not in {"bachelor", "of", "science", "arts", "in", "the", "and", "major"}]
        focus_subject = " ".join(words[-3:]) if words else college_name
        acronym = "".join(w[0].upper() for w in re.findall(r"[A-Za-z]+", degree_name) if w[0].isupper())[:6] or "DEGREE"

        has_board = any(
            kw in norm
            for kw in ("engineer", "architect", "nurs", "med", "pharm", "midwif", "account", "educ", "teach", "criminol", "agri", "fish", "forest", "marine", "social work")
        )
        duration = degree.get("duration") or ("5 Years (Undergraduate)" if "architect" in norm else "4 Years (Undergraduate)")
        licensure = degree.get("licensure") or (
            f"PRC Board Licensure ({focus_subject})"
            if has_board
            else "Non-Board / Industry & Civil Service"
        )
        overview = degree.get("description") or (
            f"Provides specialized undergraduate training in {focus_subject} under the {college_name} cluster, "
            f"combining foundational theory, applied laboratory/field practicum, and regional industry readiness."
        )

        # Derive competencies from item badges or college trait_weights
        weights = college.get("trait_weights", {})
        top_traits = [
            f"{k.capitalize()} Reasoning"
            for k, w in sorted(weights.items(), key=lambda kv: kv[1], reverse=True)
            if w >= 2
        ]
        competencies = list(degree.get("skills") or top_traits[:4] or [f"{focus_subject} Practice", "Applied Research", "Field Practicum"])
        careers = list(
            degree.get("careers")
            or [
                f"{focus_subject} Specialist",
                f"{college_name} Practitioner",
                "Public / LGU Program Officer",
                "Research & Industry Consultant",
            ]
        )
        code = degree.get("code") or acronym

    return {
        "code": code,
        "duration": duration,
        "licensure": licensure,
        "overview": overview,
        "careers": careers,
        "competencies": competencies,
        "icon": icon_name,
        "cluster_tagline": cluster_tagline,
    }