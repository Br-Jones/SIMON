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
