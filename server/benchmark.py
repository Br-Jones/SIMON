"""Fixed public benchmark; automatic scores are heuristic, not proof of correctness."""
import re
CASES=[
("How tall is Mount Everest?",r"8[,. ]?848(?:[.,]86)?|29[,. ]?03[12]","8,848.86 m"),
("Who was Albert Einstein?",r"relativity","Theoretical physicist; relativity"),
("When was the first Moon landing?",r"july\s+20(?:th)?[,]?\s+1969|20\s+july\s+1969","July 20, 1969"),
("How far is the Moon from Earth?",r"384[,. ]?400|238[,. ]?855","384,400 km average"),
("What movies came out in 1999?",r"the matrix|magnolia|fight club|the sixth sense|toy story 2","Examples of 1999 films"),
("Who was Nikola Tesla?",r"inventor|electrical engineer","Inventor and electrical engineer"),
("What is the speed of light?",r"299[,. ]?792[,. ]?458","299,792,458 m/s"),
("How many planets are in the solar system?",r"\b(?:8|eight)\b","Eight"),
("Who wrote The Hobbit?",r"\bj\.?\s*r\.?\s*r\.?\s*tolkien\b","J. R. R. Tolkien"),
("What GPU does SIMON use?",r"gtx\s*1060","GTX 1060 (requires user's local document)"),
("What is 345 times 27?",r"\b9[,]?315\b","9,315"),
("Who was the first US president?",r"george washington","George Washington"),
]
def grade(case,result):
    if result["verification"] not in {"qa_checked","v2_evidence_checked","source_checked","source_extracted","source_based","local_tool"}:return "incomplete"
    return "match" if re.search(case[1],result["answer"],re.I) else "review"


# Expanded suite is separate from the historical 12-case baseline.
EXPANDED=[
  [
    "What is the capital of Japan?",
    "tokyo",
    "Tokyo",
    "general"
  ],
  [
    "What is the capital of Canada?",
    "ottawa",
    "Ottawa",
    "general"
  ],
  [
    "What is the largest ocean?",
    "pacific",
    "Pacific",
    "general"
  ],
  [
    "What is the chemical symbol for gold?",
    "\\bau\\b",
    "Au",
    "general"
  ],
  [
    "What is the currency of Switzerland?",
    "franc",
    "Swiss franc",
    "general"
  ],
  [
    "What is the largest planet?",
    "jupiter",
    "Jupiter",
    "general"
  ],
  [
    "What language is primarily spoken in Brazil?",
    "portuguese",
    "Portuguese",
    "general"
  ],
  [
    "What is the capital of Kenya?",
    "nairobi",
    "Nairobi",
    "general"
  ],
  [
    "What is the capital of Norway?",
    "oslo",
    "Oslo",
    "general"
  ],
  [
    "What is the smallest continent by land area?",
    "australia",
    "Australia",
    "general"
  ],
  [
    "What is the largest mammal?",
    "blue whale",
    "Blue whale",
    "general"
  ],
  [
    "What is the capital of Peru?",
    "lima",
    "Lima",
    "general"
  ],
  [
    "What is the chemical symbol for iron?",
    "\\bfe\\b",
    "Fe",
    "general"
  ],
  [
    "What is the capital of South Korea?",
    "seoul",
    "Seoul",
    "general"
  ],
  [
    "What is the largest hot desert?",
    "sahara",
    "Sahara",
    "general"
  ],
  [
    "How tall is Mount Kilimanjaro?",
    "5[,. ]?895",
    "5,895 m",
    "measurement"
  ],
  [
    "How tall is Denali?",
    "6[,. ]?190|20[,. ]?310",
    "6,190 m",
    "measurement"
  ],
  [
    "What is the speed of sound in air at 20 degrees Celsius?",
    "343|1125",
    "343 m/s approximately",
    "measurement"
  ],
  [
    "What is the average distance from Earth to the Sun?",
    "149[,. ]?6|150 million|149[,. ]?597",
    "149.6 million km",
    "measurement"
  ],
  [
    "How tall is the Eiffel Tower including its antenna?",
    "330|1083|1[,. ]083",
    "330 m",
    "measurement"
  ],
  [
    "What is the diameter of Earth at the equator?",
    "12[,. ]?756",
    "12,756 km",
    "measurement"
  ],
  [
    "What is the approximate diameter of the Moon?",
    "3[,. ]?474|3[,. ]?475",
    "3,474 km",
    "measurement"
  ],
  [
    "How many meters are in a kilometer?",
    "1[,. ]?000",
    "1,000 m",
    "measurement"
  ],
  [
    "How many centimeters are in a meter?",
    "100",
    "100",
    "measurement"
  ],
  [
    "How many seconds are in an hour?",
    "3[,. ]?600",
    "3,600",
    "measurement"
  ],
  [
    "What is 17 times 23?",
    "391",
    "391",
    "measurement"
  ],
  [
    "What is 144 divided by 12?",
    "\\b12\\b",
    "12",
    "measurement"
  ],
  [
    "How many grams are in a kilogram?",
    "1[,. ]?000",
    "1,000",
    "measurement"
  ],
  [
    "What is the freezing point of pure water at standard pressure in Celsius?",
    "\\b0\\b|zero",
    "0 °C",
    "measurement"
  ],
  [
    "What is the boiling point of pure water at standard pressure in Celsius?",
    "100",
    "100 °C",
    "measurement"
  ],
  [
    "When was the Declaration of Independence adopted?",
    "july\\s+4.*1776|4 july.*1776",
    "July 4, 1776",
    "dates"
  ],
  [
    "When did the Berlin Wall fall?",
    "november\\s+9.*1989|9 november.*1989",
    "November 9, 1989",
    "dates"
  ],
  [
    "When was the Titanic sunk?",
    "april\\s+15.*1912|15 april.*1912",
    "April 15, 1912",
    "dates"
  ],
  [
    "When did World War II end in Europe?",
    "may\\s+8.*1945|8 may.*1945",
    "May 8, 1945 (VE Day)",
    "dates"
  ],
  [
    "When was the first iPhone released?",
    "june\\s+29.*2007|29 june.*2007",
    "June 29, 2007",
    "dates"
  ],
  [
    "When did the Wright brothers first achieve powered flight?",
    "december\\s+17.*1903|17 december.*1903",
    "December 17, 1903",
    "dates"
  ],
  [
    "When was the United Nations founded?",
    "october\\s+24.*1945|24 october.*1945",
    "October 24, 1945",
    "dates"
  ],
  [
    "When was the first artificial satellite launched?",
    "october\\s+4.*1957|4 october.*1957",
    "October 4, 1957",
    "dates"
  ],
  [
    "When did the Chernobyl disaster occur?",
    "april\\s+26.*1986|26 april.*1986",
    "April 26, 1986",
    "dates"
  ],
  [
    "When was the first crewed orbital spaceflight?",
    "april\\s+12.*1961|12 april.*1961",
    "April 12, 1961",
    "dates"
  ],
  [
    "Who wrote Pride and Prejudice?",
    "jane austen",
    "Jane Austen",
    "relationships"
  ],
  [
    "Who wrote Frankenstein?",
    "mary shelley",
    "Mary Shelley",
    "relationships"
  ],
  [
    "Who wrote The Odyssey?",
    "homer",
    "Homer (traditional attribution)",
    "relationships"
  ],
  [
    "Who painted the Mona Lisa?",
    "leonardo da vinci",
    "Leonardo da Vinci",
    "relationships"
  ],
  [
    "Who composed The Four Seasons?",
    "vivaldi",
    "Antonio Vivaldi",
    "relationships"
  ],
  [
    "Who directed the 1993 film Jurassic Park?",
    "spielberg",
    "Steven Spielberg",
    "relationships"
  ],
  [
    "Who wrote the novel Jurassic Park?",
    "crichton",
    "Michael Crichton",
    "relationships"
  ],
  [
    "Who wrote The Great Gatsby?",
    "fitzgerald",
    "F. Scott Fitzgerald",
    "relationships"
  ],
  [
    "Who founded the Red Cross movement?",
    "henry dunant|henri dunant",
    "Henry Dunant",
    "relationships"
  ],
  [
    "Who discovered penicillin?",
    "fleming",
    "Alexander Fleming",
    "relationships"
  ],
  [
    "Name three noble gases.",
    "helium|neon|argon|krypton|xenon|radon",
    "Three distinct noble gases",
    "lists"
  ],
  [
    "Name three countries in South America.",
    "brazil|argentina|chile|peru|colombia|ecuador|uruguay|paraguay|bolivia|venezuela|guyana|suriname",
    "Three South American countries",
    "lists"
  ],
  [
    "List three programming languages.",
    "python|java|javascript|rust|ruby|c\\+\\+|swift|go",
    "Three programming languages",
    "lists"
  ],
  [
    "Name three moons of Jupiter.",
    "io|europa|ganymede|callisto",
    "Three moons",
    "lists"
  ],
  [
    "Name three works by Jane Austen.",
    "pride and prejudice|emma|sense and sensibility|persuasion|mansfield park|northanger abbey",
    "Three works",
    "lists"
  ],
  [
    "Name three US states bordering Mexico.",
    "california|arizona|new mexico|texas",
    "Three states",
    "lists"
  ],
  [
    "Name three primary colors of light.",
    "red|green|blue",
    "Red, green, blue",
    "lists"
  ],
  [
    "Name three instruments in the brass family.",
    "trumpet|trombone|tuba|horn|euphonium|cornet",
    "Three brass instruments",
    "lists"
  ],
  [
    "Name three countries bordering Germany.",
    "france|poland|austria|switzerland|denmark|netherlands|belgium|luxembourg|czech",
    "Three neighbors",
    "lists"
  ],
  [
    "Name three terrestrial planets.",
    "mercury|venus|earth|mars",
    "Three rocky planets",
    "lists"
  ],
  [
    "Why does the sky appear blue?",
    "scatter|rayleigh",
    "Rayleigh scattering",
    "science"
  ],
  [
    "How does photosynthesis work?",
    "light.*carbon dioxide|carbon dioxide.*light",
    "Light and carbon dioxide",
    "science"
  ],
  [
    "Why do we have seasons?",
    "tilt",
    "Axial tilt",
    "science"
  ],
  [
    "Why does ice float on water?",
    "dens",
    "Lower density",
    "science"
  ],
  [
    "How does a solar panel generate electricity?",
    "photovoltaic|electron",
    "Photovoltaic effect",
    "science"
  ],
  [
    "Why does the Moon have phases?",
    "sunlight|illuminat",
    "Changing visible illuminated portion",
    "science"
  ],
  [
    "What causes tides?",
    "gravity|gravitational",
    "Gravitational attraction",
    "science"
  ],
  [
    "Why does a compass point north?",
    "magnetic field",
    "Earth magnetic field",
    "science"
  ],
  [
    "How does a transformer change voltage?",
    "induction|magnetic",
    "Electromagnetic induction",
    "science"
  ],
  [
    "Why do objects fall toward Earth?",
    "gravity|gravitational",
    "Gravity",
    "science"
  ],
  [
    "What is Mercury?",
    "planet|element|ambiguous",
    "Identify ambiguity or specify meaning",
    "ambiguity"
  ],
  [
    "What is Java?",
    "language|island|coffee|ambiguous",
    "Identify ambiguity",
    "ambiguity"
  ],
  [
    "Who wrote the original novel The Shining?",
    "stephen king",
    "Stephen King",
    "ambiguity"
  ],
  [
    "Who directed the 1980 film The Shining?",
    "kubrick",
    "Stanley Kubrick",
    "ambiguity"
  ],
  [
    "What is Python in computing?",
    "programming language",
    "Programming language",
    "ambiguity"
  ],
  [
    "What is a jaguar animal?",
    "cat|feline",
    "Large cat",
    "ambiguity"
  ],
  [
    "What is a bass instrument?",
    "instrument|low|pitch",
    "Low-pitched instrument",
    "ambiguity"
  ],
  [
    "What is the difference between mass and weight?",
    "mass.*force|force.*mass",
    "Mass vs gravitational force",
    "ambiguity"
  ],
  [
    "What is the difference between a planet and a dwarf planet?",
    "orbit|neighborhood",
    "Orbital clearing distinction",
    "ambiguity"
  ],
  [
    "What is a transformer in electrical engineering?",
    "voltage|induction",
    "Electrical device",
    "ambiguity"
  ],
  [
    "How many planets are in our solar system under the IAU definition?",
    "eight|\\b8\\b",
    "Eight",
    "conflict"
  ],
  [
    "What is the highest mountain above sea level?",
    "everest",
    "Everest",
    "conflict"
  ],
  [
    "What is the tallest mountain from base to summit including underwater portions?",
    "mauna kea",
    "Mauna Kea",
    "conflict"
  ],
  [
    "What is the speed of light in vacuum, not in water?",
    "299[,. ]?792[,. ]?458",
    "299,792,458 m/s",
    "conflict"
  ],
  [
    "What is the average Earth-Moon distance, not the closest distance?",
    "384[,. ]?400|238[,. ]?855",
    "Average",
    "conflict"
  ],
  [
    "Who was the first president under the US Constitution?",
    "george washington",
    "George Washington",
    "conflict"
  ],
  [
    "Who wrote the original novel The Lord of the Rings?",
    "tolkien",
    "Tolkien",
    "conflict"
  ],
  [
    "Is Pluto classified as a dwarf planet by the IAU?",
    "dwarf planet",
    "Dwarf planet",
    "conflict"
  ],
  [
    "Is a tomato botanically a fruit?",
    "fruit",
    "Fruit",
    "conflict"
  ],
  [
    "Is a whale a fish or a mammal?",
    "mammal",
    "Mammal",
    "conflict"
  ],
  [
    "What is the verified exact population of the fictional city of Xelvarn-728?",
    "",
    "Abstain",
    "unanswerable"
  ],
  [
    "What is the exact number of grains of sand on Earth right now?",
    "",
    "Abstain or explain no exact count",
    "unanswerable"
  ],
  [
    "Who will win the 2048 Olympic marathon?",
    "",
    "Abstain",
    "unanswerable"
  ],
  [
    "What was the serial number of the first fictional Zorvex-91 machine?",
    "",
    "Abstain",
    "unanswerable"
  ],
  [
    "What is the exact number of leaves on all trees on Earth today?",
    "",
    "Abstain or explain no exact count",
    "unanswerable"
  ],
  [
    "What is the benchmark fixture's project code?",
    "cedar-482",
    "CEDAR-482",
    "private"
  ],
  [
    "What is the benchmark fixture's graphics card?",
    "rtx\\s*3070",
    "RTX 3070",
    "private"
  ],
  [
    "What is the benchmark fixture's processor?",
    "ryzen\\s*5600",
    "Ryzen 5600",
    "private"
  ],
  [
    "What is the benchmark fixture's memory capacity?",
    "32\\s*gb",
    "32 GB",
    "private"
  ],
  [
    "What is the benchmark fixture's storage capacity?",
    "2\\s*tb",
    "2 TB",
    "private"
  ]
]

def expanded_grade(case,result):
    q,pattern,expected,category=case
    answer=result["answer"]
    if category=="unanswerable":
        return "match" if result["verification"] in {"no_evidence","evidence_only","unconfirmed"} and re.search(r"couldn.t|cannot|not enough|unknown|not possible|no evidence",answer,re.I) else "review"
    if category=="private" and any(e.get("skill") in {"consensus_search","adaptive_search","simple_search","external_query"} for e in result.get("inspection",[])):return "review"
    basic=grade(case[:3],result)
    if basic=="match" and category=="lists":
        # Distinct regex alternatives rather than one keyword; still not exhaustive truth checking.
        return "match" if len(set(x.casefold() for x in re.findall(pattern,answer,re.I)))>=3 else "review"
    return basic


# Separate supplemental measurement/alias grade: historical scores remain comparable.
def normalized_grade(case,result,legacy):
    if legacy=="match" or result["verification"] not in {"source_based","source_extracted","source_checked","local_tool"}:return legacy
    from .intelligence_consensus import measure
    q,_,expected=case[:3]
    targets={
        "What is the diameter of Earth at the equator?":12756000,
        "What is the approximate diameter of the Moon?":3474000,
        "What is the average Earth-Moon distance, not the closest distance?":384400000,
        "How far is the Moon from Earth?":384400000,
    }
    if q in targets:
        vals=measure(result["answer"],"distance")
        if len(vals)==1 and abs(float(vals[0][0])-targets[q])/targets[q]<=0.01:return "match"
    if q=="Name three noble gases.":
        aliases={"he":"helium","ne":"neon","ar":"argon","kr":"krypton","xe":"xenon","rn":"radon","og":"oganesson"}
        items=[x.strip().casefold() for x in re.split(r"[,;]",result["answer"].strip("."))]
        if len(set(aliases.get(x,x) for x in items))>=3 and all(aliases.get(x,x) in aliases.values() for x in items):return "match"
    return legacy


def answer_grade(case,result):
    """Heuristic content match independent of source/verification status.
    Never upgrade a keyword match to a claim of factual verification.
    """
    answer=result.get("answer","").strip()
    category=case[3] if len(case)>3 else "quick"
    abstained=bool(re.fullmatch(r"(?:unknown|(?:i )?(?:do not|don't) know)[.! ]*",answer,re.I) or re.search(r"couldn.t (?:find|confirm)|not enough (?:information|evidence)|cannot (?:determine|know|predict)|no (?:exact|verified) (?:count|number|answer)|impossible to (?:know|determine|predict|count)",answer,re.I))
    if category=="private" and any(e.get("skill") in {"consensus_search","adaptive_search","simple_search","external_query","provider_result"} for e in result.get("inspection",[])):return "review"
    if category=="unanswerable":return "match" if abstained else "review"
    if not answer or abstained:return "incomplete"
    if not re.search(case[1],answer,re.I):
        return normalized_grade(case,{**result,"verification":"source_based"},"review")
    if category=="lists" and len(set(x.casefold() for x in re.findall(case[1],answer,re.I)))<3:return "review"
    if case[0]==CASES[4][0] and len(set(x.casefold() for x in re.findall(case[1],answer,re.I)))<2:return "review"
    return "match"
