"""Fictional data for the seed_initial command. No real people or addresses."""

CITY = "Bengaluru"
EMAIL_DOMAIN = "example.com"

# The short code is used in usernames and doctor registration numbers.
CLINICS = [
    {
        "code": "BEL",
        "branch_code": "CF-BLR-BEL",
        "area": "Bellandur",
        "address": "101 Sample Lake Road, Bellandur, Bengaluru",
        "phone_number": "+91 00000 00101",
    },
    {
        "code": "SAR",
        "branch_code": "CF-BLR-SAR",
        "area": "Sarjapur",
        "address": "202 Sample Garden Road, Sarjapur, Bengaluru",
        "phone_number": "+91 00000 00102",
    },
    {
        "code": "WHT",
        "branch_code": "CF-BLR-WHT",
        "area": "Whitefield",
        "address": "303 Sample Park Avenue, Whitefield, Bengaluru",
        "phone_number": "+91 00000 00103",
    },
    {
        "code": "KOR",
        "branch_code": "CF-BLR-KOR",
        "area": "Koramangala",
        "address": "404 Sample Market Street, Koramangala, Bengaluru",
        "phone_number": "+91 00000 00104",
    },
]

DEPARTMENTS = [
    {
        "code": "GM",
        "name": "General Medicine",
        "description": "Diagnosis and ongoing care for common illnesses and long-term conditions.",
        "specialization": "General Medicine",
        "qualification": "MBBS, MD (General Medicine)",
        "consultation_fee": 500,
    },
    {
        "code": "DERM",
        "name": "Dermatology",
        "description": "Care for skin, hair and nail conditions.",
        "specialization": "Dermatology",
        "qualification": "MBBS, MD (Dermatology)",
        "consultation_fee": 700,
    },
    {
        "code": "ORTH",
        "name": "Orthopedics",
        "description": "Treatment of bone, joint and muscle injuries and conditions.",
        "specialization": "Orthopedics",
        "qualification": "MBBS, MS (Orthopedics)",
        "consultation_fee": 800,
    },
]

# (clinic code, department code): [(first name, last name, years of experience)]
# Positions form part of the registration number, so do not reorder entries.
DOCTORS = {
    ("BEL", "GM"): [("Aarav", "Menon", 12), ("Diya", "Kulkarni", 7)],
    ("BEL", "DERM"): [("Ishaan", "Bhat", 9), ("Meera", "Saxena", 14)],
    ("BEL", "ORTH"): [("Rohan", "Pillai", 16), ("Kavya", "Deshmukh", 6)],
    ("SAR", "GM"): [("Vivaan", "Hegde", 10), ("Ananya", "Chopra", 5)],
    ("SAR", "DERM"): [("Nikhil", "Varma", 8), ("Tara", "Fernandes", 11)],
    ("SAR", "ORTH"): [("Aditya", "Shetty", 18), ("Pooja", "Nambiar", 9)],
    ("WHT", "GM"): [("Karan", "Malhotra", 13), ("Sneha", "Iyengar", 8)],
    ("WHT", "DERM"): [("Arjun", "Dutta", 6), ("Riya", "Kamath", 10)],
    ("WHT", "ORTH"): [("Dev", "Rangan", 15), ("Nisha", "Thomas", 7)],
    ("KOR", "GM"): [("Siddharth", "Joshi", 11), ("Leela", "Krishnan", 17)],
    ("KOR", "DERM"): [("Manav", "Kapoor", 5), ("Aditi", "Rao", 12)],
    ("KOR", "ORTH"): [("Varun", "Naidu", 14), ("Sara", "Mathew", 8)],
}

RECEPTIONISTS = {
    "BEL": ("Priya", "Nair"),
    "SAR": ("Rahul", "Gowda"),
    "WHT": ("Neha", "Banerjee"),
    "KOR": ("Imran", "Qureshi"),
}
