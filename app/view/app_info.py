"""Application metadata and release constants for Path.AI (View layer)."""

APP_NAME = "Path.AI"
APP_TAGLINE = "College Program & HEI Recommender for Camarines Sur"
APP_VERSION = "1.0.1"
COURSE_INFO = "CCCS 106 — Application Development & Emerging Technologies (CS3A)"
INSTITUTION = "College of Computer Studies, Camarines Sur Polytechnic Colleges"

TEAM_MEMBERS: list[dict[str, str]] = [
    {
        "name": "Kurt Rainier B. Aquino",
        "role": "UI/UX & Frontend Lead (Requirements Engineering)",
        "focus": "Responsive Flet views, Dark Mode theme, 5-circle Likert intake, and summary views",
    },
    {
        "name": "Jaressen Kyle Salcedo",
        "role": "Data Modeling & Persistence Lead",
        "focus": "Relational HEI/program dataset, SQLite persistence, and schema validation",
    },
    {
        "name": "Chris Jericho Francisco",
        "role": "Matching Engine, Testing & Release Lead",
        "focus": "Triple-layer recommendation scoring, pytest suite, CI, and standalone packaging",
    },
]