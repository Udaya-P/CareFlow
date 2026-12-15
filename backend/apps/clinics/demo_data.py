"""Fictional content for the seed_demo command.

Nothing here describes a real person or gives medical advice.
"""

PREFIX = "[Synthetic demo]"
AI_MODEL_NAME = "synthetic-demo"

# (first name, last name, gender, year of birth)
# Positions identify records, so do not reorder or remove entries.
PATIENTS = [
    ("Asha", "Verma", "FEMALE", 1988),
    ("Bharat", "Solanki", "MALE", 1975),
    ("Charu", "Mistry", "FEMALE", 1993),
    ("Dinesh", "Gokhale", "MALE", 1961),
    ("Esha", "Talwar", "FEMALE", 2001),
    ("Farhan", "Sheikh", "MALE", 1984),
    ("Gauri", "Apte", "FEMALE", 1957),
    ("Harish", "Bose", "MALE", 1969),
    ("Indu", "Chandran", "FEMALE", 1979),
    ("Jatin", "Arora", "MALE", 1996),
    ("Kiran", "Dsouza", "OTHER", 1990),
    ("Lata", "Purohit", "FEMALE", 1948),
    ("Mohan", "Reddy", "MALE", 1952),
    ("Nandini", "Sen", "FEMALE", 1986),
    ("Omkar", "Jadhav", "MALE", 2004),
    ("Pallavi", "Grover", "FEMALE", 1991),
    ("Quasim", "Ansari", "MALE", 1973),
    ("Rekha", "Bisht", "FEMALE", 1965),
    ("Suresh", "Lobo", "MALE", 1981),
    ("Trisha", "Majumdar", "FEMALE", 1999),
    ("Uday", "Thakur", "MALE", 1977),
    ("Vidya", "Raman", "FEMALE", 1983),
    ("Waseem", "Khan", "MALE", 1994),
    ("Yamini", "Puri", "FEMALE", 1970),
    ("Zubin", "Contractor", "MALE", 1959),
    ("Amrita", "Gill", "FEMALE", 1997),
    ("Balaji", "Subramani", "MALE", 1967),
    ("Chitra", "Wagle", "FEMALE", 1954),
    ("Deepak", "Oberoi", "MALE", 1989),
    ("Ekta", "Sabharwal", "FEMALE", 2012),
    ("Firoz", "Irani", "MALE", 1945),
    ("Geeta", "Mahajan", "FEMALE", 1972),
    ("Hemant", "Dixit", "MALE", 1985),
    ("Ishita", "Lahiri", "FEMALE", 2006),
    ("Jay", "Parekh", "MALE", 2015),
    ("Komal", "Bedi", "FEMALE", 1992),
    ("Lokesh", "Anand", "MALE", 1980),
    ("Mitali", "Ghosh", "FEMALE", 1976),
    ("Naveen", "Prabhu", "MALE", 1998),
    ("Oviya", "Selvam", "FEMALE", 1987),
    ("Pranav", "Khanna", "MALE", 2009),
    ("Radhika", "Sule", "FEMALE", 1963),
    ("Sameer", "Walia", "UNDISCLOSED", 1995),
    ("Tanvi", "Kothari", "FEMALE", 2002),
    ("Umesh", "Rawat", "MALE", 1966),
    ("Veena", "Murthy", "FEMALE", 1950),
    ("Yash", "Agarwal", "MALE", 2000),
    ("Zoya", "Merchant", "FEMALE", 1982),
    ("Anil", "Tiwari", "MALE", 1956),
    ("Bhavna", "Shah", "FEMALE", 1978),
]

NEIGHBOURHOODS = [
    "Bellandur",
    "Sarjapur",
    "Whitefield",
    "Koramangala",
    "Indiranagar",
    "Marathahalli",
]

# Keyed by the department code used in seed_data.
VISITS = {
    "GM": [
        {
            "reason": "Tiredness and mild fever for three days",
            "symptoms": "Tiredness, mild fever and headache.",
            "diagnosis": "Example viral illness",
            "plan": "Example plan: rest, fluids and a review if symptoms continue.",
        },
        {
            "reason": "Routine blood pressure review",
            "symptoms": "No new symptoms reported.",
            "diagnosis": "Example stable blood pressure",
            "plan": "Example plan: keep a home reading diary and return for review.",
        },
        {
            "reason": "Persistent cough",
            "symptoms": "Dry cough for two weeks, worse at night.",
            "diagnosis": "Example upper airway irritation",
            "plan": "Example plan: avoid triggers and review in two weeks.",
        },
        {
            "reason": "Annual health check",
            "symptoms": "None reported.",
            "diagnosis": "Example routine health check",
            "plan": "Example plan: routine tests and a yearly follow-up.",
        },
    ],
    "DERM": [
        {
            "reason": "Itchy rash on both arms",
            "symptoms": "Itching and redness on both forearms.",
            "diagnosis": "Example contact irritation",
            "plan": "Example plan: avoid the suspected irritant and review.",
        },
        {
            "reason": "Acne follow-up",
            "symptoms": "Fewer new spots since the last visit.",
            "diagnosis": "Example improving acne",
            "plan": "Example plan: continue the skin care routine.",
        },
        {
            "reason": "Dry, flaky scalp",
            "symptoms": "Flaking and mild itching of the scalp.",
            "diagnosis": "Example scalp dryness",
            "plan": "Example plan: adjust hair care and review in a month.",
        },
        {
            "reason": "Mole check",
            "symptoms": "No change in size or colour noticed.",
            "diagnosis": "Example unchanged mole",
            "plan": "Example plan: take photos and compare at the next visit.",
        },
    ],
    "ORTH": [
        {
            "reason": "Knee pain when climbing stairs",
            "symptoms": "Aching in the right knee after activity.",
            "diagnosis": "Example knee strain",
            "plan": "Example plan: modified activity and guided exercises.",
        },
        {
            "reason": "Lower back pain",
            "symptoms": "Lower back stiffness after long periods of sitting.",
            "diagnosis": "Example posture-related back pain",
            "plan": "Example plan: posture changes and stretching.",
        },
        {
            "reason": "Ankle injury follow-up",
            "symptoms": "Less swelling, with mild pain when walking.",
            "diagnosis": "Example healing ankle sprain",
            "plan": "Example plan: gradual return to activity.",
        },
        {
            "reason": "Shoulder stiffness",
            "symptoms": "Reduced range of movement in the left shoulder.",
            "diagnosis": "Example shoulder stiffness",
            "plan": "Example plan: mobility exercises and review.",
        },
    ],
}

# Placeholders only, so that nothing can be read as a real prescription.
MEDICATIONS = [
    "Demo Medication A",
    "Demo Medication B",
    "Demo Medication C",
    "Demo Medication D",
    "Demo Medication E",
    "Demo Medication F",
]

CANCELLATION_REASONS = [
    "Patient is travelling",
    "Patient is feeling better",
    "Work commitment",
    "Booked by mistake",
]
