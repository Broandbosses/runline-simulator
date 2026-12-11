"""Synthetic, PII-free combinatorial name pools for realistic persona generation."""

from __future__ import annotations

import random

FIRST_NAMES: tuple[str, ...] = (
    "Aarav", "Abigail", "Adrian", "Aisha", "Akira", "Alejandro", "Alexa", "Amara",
    "Amelia", "Amir", "Ananya", "Andre", "Andrew", "Angela", "Anika", "Anthony",
    "Aria", "Arthur", "Ashwin", "Audrey", "Beatrice", "Benjamin", "Bianca", "Brandon",
    "Brianna", "Caleb", "Camila", "Carlos", "Carmen", "Caroline", "Catherine", "Chidi",
    "Chloe", "Christian", "Claire", "Clara", "Connor", "Daniel", "Darius", "David",
    "Deepak", "Delilah", "Devon", "Diego", "Dominic", "Dylan", "Elena", "Eli",
    "Elijah", "Elisa", "Elizabeth", "Emily", "Emma", "Eric", "Erica", "Ethan",
    "Eva", "Evelyn", "Farah", "Felix", "Fiona", "Gabriel", "Gavin", "Grace",
    "Hannah", "Haruto", "Hassan", "Hazel", "Hector", "Helena", "Henry", "Hiroshi",
    "Hugo", "Ian", "Ibrahim", "Imani", "Ingrid", "Isaac", "Isabel", "Isabella",
    "Jack", "Jacob", "Jade", "James", "Jasmine", "Jason", "Javier", "Jayden",
    "Jenna", "Jeremy", "Jessica", "Jia", "Jillian", "Joel", "Jordan", "Jose",
    "Joseph", "Joshua", "Julia", "Julian", "Kaito", "Kamala", "Kara", "Karen",
    "Karthik", "Katherine", "Kayla", "Keiko", "Kenneth", "Kevin", "Kieran", "Kira",
    "Laila", "Laura", "Lauren", "Leah", "Leo", "Liam", "Lillian", "Linnea",
    "Logan", "Lucas", "Lucia", "Luis", "Luke", "Lydia", "Madeline", "Maeve",
    "Malik", "Marcus", "Maria", "Mariam", "Marissa", "Mark", "Marta", "Mateo",
    "Matthew", "Maya", "Megan", "Mei", "Melanie", "Melissa", "Mia", "Michael",
    "Miguel", "Mina", "Miriam", "Mohamed", "Morgan", "Nadia", "Naomi", "Natalie",
    "Nathan", "Neel", "Nia", "Nicholas", "Nicole", "Nikhil", "Nina", "Noah",
    "Nora", "Oliver", "Olivia", "Omar", "Oscar", "Owen", "Paige", "Paloma",
    "Patrick", "Paul", "Peter", "Priya", "Quentin", "Rachel", "Rafael", "Rohan",
    "Rosa", "Ruby", "Ryan", "Sabrina", "Samira", "Samuel", "Sanjay", "Sara",
    "Sarah", "Sasha", "Scott", "Sebastian", "Selena", "Serena", "Shreya", "Sienna",
    "Simon", "Sofia", "Sophia", "Soren", "Stefan", "Stella", "Stephanie", "Steven",
    "Sydney", "Tariq", "Tessa", "Theo", "Thomas", "Timothy", "Toby", "Tristan",
    "Uma", "Valeria", "Vanessa", "Victor", "Victoria", "Vikram", "Vincent", "Vivian",
    "Wesley", "William", "Xavier", "Yara", "Yasmin", "Yuki", "Yusuf", "Zainab",
    "Zoe", "Zara",
)

LAST_NAMES: tuple[str, ...] = (
    "Abbas", "Acosta", "Adams", "Adeyemi", "Agarwal", "Aguilar", "Ahmed", "Alvarez",
    "Andersen", "Anderson", "Aoki", "Arias", "Armstrong", "Baez", "Bailey", "Baker",
    "Banerjee", "Baptista", "Barnes", "Barrett", "Bauer", "Becker", "Bell", "Benitez",
    "Bennett", "Berger", "Bhattacharya", "Bishop", "Blackwood", "Blake", "Boyd", "Bradley",
    "Brennan", "Brooks", "Brown", "Bryant", "Burke", "Burns", "Byrne", "Cabrera",
    "Campbell", "Campos", "Carlson", "Carpenter", "Carter", "Castillo", "Castro", "Chambers",
    "Chan", "Chang", "Chatterjee", "Chavez", "Chen", "Cheng", "Cho", "Choi",
    "Chowdhury", "Christensen", "Clark", "Clarke", "Cohen", "Cole", "Coleman", "Collins",
    "Contreras", "Cook", "Cooper", "Cortez", "Costa", "Cox", "Cruz", "Cunningham",
    "Das", "Davidson", "Davis", "Dawson", "Delgado", "Diaz", "Dixon", "Dominguez",
    "Donovan", "Douglas", "Doyle", "Duarte", "Duncan", "Dunn", "Edwards", "Elias",
    "Elliott", "Ellis", "Espinoza", "Evans", "Farrell", "Fernandez", "Fischer", "Fisher",
    "Fleming", "Flores", "Ford", "Foster", "Fowler", "Fox", "Franco", "Franklin",
    "Freeman", "Fujimoto", "Gallagher", "Garcia", "Garza", "George", "Ghosh", "Gibson",
    "Gill", "Gomez", "Gonzales", "Gonzalez", "Goodman", "Gordon", "Graham", "Grant",
    "Gray", "Green", "Greene", "Griffin", "Guerrero", "Gupta", "Gutierrez", "Guzman",
    "Haddad", "Hahn", "Hall", "Hamilton", "Han", "Hansen", "Hanson", "Harper",
    "Harris", "Harrison", "Hart", "Harvey", "Hashimoto", "Hayes", "Henderson", "Henry",
    "Hernandez", "Herrera", "Hicks", "Hill", "Hoffman", "Holland", "Holmes", "Hong",
    "Howard", "Hsu", "Huang", "Hughes", "Hunt", "Hunter", "Hussain", "Ibrahim",
    "Iglesias", "Iqbal", "Ishikawa", "Jackson", "Jacobs", "Jain", "James", "Jansen",
    "Jenkins", "Jensen", "Jimenez", "Johnson", "Johnston", "Jones", "Jordan", "Joshi",
    "Kang", "Kapoor", "Kaur", "Keller", "Kelley", "Kelly", "Kennedy", "Khan",
    "Kim", "King", "Klein", "Knight", "Kobayashi", "Kowalski", "Kramer", "Krishnan",
    "Kumar", "Kuo", "Kwon", "Lambert", "Lane", "Larson", "Lau", "Lawrence",
    "Lawson", "Le", "Lee", "Leung", "Levy", "Lewis", "Li", "Lin",
    "Lindqvist", "Liu", "Long", "Lopez", "Lu", "Luna", "Lynch", "MacDonald",
    "Machado", "Mackenzie", "Maldonado", "Malik", "Manning", "Marquez", "Marshall", "Martin",
    "Martinez", "Mason", "Matthews", "McCarthy", "McCoy", "McDonald", "McGuire", "Medina",
    "Mehta", "Mejia", "Mendez", "Mendoza", "Meyer", "Miller", "Mills", "Miranda",
    "Mitchell", "Molina", "Montoya", "Moore", "Morales", "Moreno", "Morgan", "Mori",
    "Morris", "Morrison", "Morrow", "Mueller", "Mukherjee", "Munoz", "Murphy", "Murray",
    "Myers", "Nagai", "Nair", "Nakamura", "Navarro", "Nelson", "Newman", "Ng",
    "Nguyen", "Nichols", "Nielsen", "Nunez", "O'Brien", "O'Connor", "Okafor", "Oliver",
    "Olson", "Ortega", "Ortiz", "Owens", "Pacheco", "Padilla", "Palmer", "Pan",
    "Park", "Parker", "Patel", "Patterson", "Paul", "Payne", "Pearson", "Pena",
    "Perez", "Perkins", "Perry", "Peters", "Peterson", "Pham", "Phillips", "Pierce",
    "Pineda", "Porter", "Powell", "Prasad", "Price", "Pritchard", "Quinn", "Ramirez",
    "Ramos", "Rao", "Rasmussen", "Reed", "Reeves", "Reid", "Reyes", "Reynolds",
    "Ribeiro", "Rice", "Richards", "Richardson", "Rios", "Rivera", "Roberts", "Robertson",
    "Robinson", "Robles", "Rodrigues", "Rodriguez", "Rogers", "Rojas", "Romero", "Rosales",
    "Rose", "Ross", "Rossi", "Roy", "Ruiz", "Russell", "Ryan", "Saha",
    "Salazar", "Salinas", "Sanchez", "Sanders", "Sandoval", "Santana", "Santiago", "Santos",
    "Sato", "Saunders", "Schmidt", "Schneider", "Schultz", "Schwartz", "Scott", "Serrano",
    "Shah", "Sharma", "Shaw", "Shen", "Sherman", "Shin", "Silva", "Simmons",
    "Simon", "Simpson", "Singh", "Smith", "Snyder", "Solis", "Song", "Soto",
    "Spencer", "Srinivasan", "Stanley", "Steele", "Stephens", "Stevens", "Stewart", "Stone",
    "Suarez", "Subramanian", "Sullivan", "Sun", "Suzuki", "Swanson", "Syed", "Takahashi",
    "Tan", "Tanaka", "Tang", "Tate", "Taylor", "Thomas", "Thompson", "Torres",
    "Tran", "Trevino", "Trujillo", "Tsai", "Tucker", "Turner", "Ullah", "Valdez",
    "Valencia", "Vargas", "Vasquez", "Vega", "Velasquez", "Verma", "Villarreal", "Wagner",
    "Walker", "Wallace", "Walsh", "Walters", "Wang", "Ward", "Warner", "Warren",
    "Washington", "Watanabe", "Waters", "Watkins", "Watson", "Watts", "Weaver", "Webb",
    "Weber", "Webster", "Wei", "Weiss", "Welch", "Wells", "West", "Wheeler",
    "White", "Williams", "Williamson", "Willis", "Wilson", "Wolf", "Wong", "Wood",
    "Woods", "Wright", "Wu", "Xu", "Yamamoto", "Yang", "Yao", "Yates",
    "Yeh", "Yoon", "Young", "Yu", "Zamora", "Zhang", "Zhao", "Zhou",
    "Zimmerman", "Zuniga",
)


MIDDLE_INITIALS: tuple[str, ...] = (
    "", "", "", "A.", "B.", "C.", "D.", "E.", "F.", "G.", "H.", "I.",
    "J.", "K.", "L.", "M.", "N.", "O.", "P.", "Q.", "R.", "S.", "T.",
    "U.", "V.", "W.", "X.", "Y.", "Z.",
)


def sample_synthetic_name(rng: random.Random) -> str:
    """Sample a realistic, non-PII synthetic full name from 2M+ combinatorial pools."""
    mid = rng.choice(MIDDLE_INITIALS)
    if mid:
        return f"{rng.choice(FIRST_NAMES)} {mid} {rng.choice(LAST_NAMES)}"
    return f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
