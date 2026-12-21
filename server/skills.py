import re
import ast
import operator
from decimal import Decimal
from datetime import datetime
from pint import UnitRegistry

units = UnitRegistry()
SMALL = dict(zip("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(), range(20)))
TENS = dict(zip("twenty thirty forty fifty sixty seventy eighty ninety".split(), range(20,100,10)))
WORDS = {**SMALL, **TENS, "hundred":100, "thousand":1000, "million":1000000}
def normalize(text):
    text = text.lower().replace("−","-")
    pattern = r"\b(?:" + "|".join(WORDS) + r")(?:[\s-]+(?:(?:and\s+)?(?:" + "|".join(WORDS) + r")))*\b"
    def convert(m):
        total = current = 0
        for w in re.split(r"[\s-]+",m.group()):
            if w == "and": continue
            n = WORDS[w]
            if n == 100: current = max(current,1)*n
            elif n >= 1000: total += max(current,1)*n; current=0
            else: current += n
        return str(total+current)
    text = re.sub(pattern,convert,text)
    text = re.sub(r"(\d+) and a half\b",r"\1.5",text)
    return text

OPS = {ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv}
def arithmetic(expr):
    if len(expr)>100: raise ValueError("Expression too long")
    def walk(node):
        if isinstance(node,ast.Constant) and type(node.value) in (int,float): return Decimal(str(node.value))
        if isinstance(node,ast.UnaryOp) and isinstance(node.op,(ast.USub,ast.UAdd)):
            return (-1 if isinstance(node.op,ast.USub) else 1)*walk(node.operand)
        if isinstance(node,ast.BinOp) and type(node.op) in OPS: return OPS[type(node.op)](walk(node.left),walk(node.right))
        raise ValueError("Unsupported calculation")
    return walk(ast.parse(expr,mode="eval").body)

def fmt(n):
    return format(n.normalize(),"f") if isinstance(n,Decimal) else f"{n:.10g}"

ALIASES = {"feet":"foot","inches":"inch","cups":"cup","ounces":"fluid_ounce","ounce":"fluid_ounce","fluid ounces":"fluid_ounce","fluid ounce":"fluid_ounce","gallons":"gallon","quarts":"quart","tablespoons":"tablespoon","teaspoons":"teaspoon"}
ALLOWED = {"inch","inches","foot","feet","yard","yards","mile","miles","meter","meters","centimeter","centimeters","millimeter","millimeters","kilometer","kilometers","cup","cups","gallon","gallons","quart","quarts","liter","liters","milliliter","milliliters","teaspoon","teaspoons","tablespoon","tablespoons","fluid ounce","fluid ounces","ounce","ounces","kilogram","kilograms","gram","grams","pound","pounds"}
ALLOWED.update({"second","seconds","minute","minutes","hour","hours","day","days","week","weeks"})
NUM = r"(-?\d+(?:\.\d+)?)"
UNIT = "("+"|".join(sorted(ALLOWED,key=len,reverse=True))+")"
def route(text):
    t=normalize(text.replace("’", "'")).strip().rstrip("?.!")
    if re.fullmatch(r"(?:what(?:'s| is) (?:the )?(?:current )?time|what time is it|tell me (?:the |current )?time|current time|time)(?: right now| now| here)?",t):
        return ("clock",datetime.now().strftime("It's %I:%M %p.").replace(" 0"," "),None)
    if re.fullmatch(r"(?:what(?:'s| is) (?:the |today's )?date|what(?: day| date) is it|what day is today|(?:today's|current) date|date)(?: today)?",t):
        return ("clock",datetime.now().strftime("Today is %A, %B %d, %Y."),None)
    if re.search(r"\btimer\b",t) and re.search(r"\b(set|start|create)\b",t):
        durations=re.findall(NUM+r"\s*(hours?|minutes?|seconds?)\b",t)
        seconds=sum(float(n)*({"h":3600,"m":60,"s":1}[u[0]]) for n,u in durations)
        if not 0<seconds<=604800: return ("timer","Please specify a timer between one second and seven days.",None)
        return ("timer",f"Timer set for {fmt(seconds)} seconds.",{"seconds":seconds})
    t=re.sub(r"^(how many .+? (?:are )?in )an? ",lambda m:m[1]+"1 ",t)
    m=re.fullmatch(r"(?:how many )?"+UNIT+r" (?:are )?in "+NUM+r"\s*"+UNIT,t)
    if m: target,n,source=m.groups()
    else:
        m=re.fullmatch(r"(?:convert )?"+NUM+r"\s*"+UNIT+r"\s+(?:to|in|into)\s+"+UNIT,t)
        if m: n,source,target=m.groups()
    if m:
        try:
            if source in {"ounce","ounces"} or target in {"ounce","ounces"}:
                other=target if source in {"ounce","ounces"} else source
                if other not in {"cup","cups","gallon","gallons","quart","quarts","liter","liters","milliliter","milliliters","teaspoon","teaspoons","tablespoon","tablespoons","fluid ounce","fluid ounces"}:
                    return ("conversion","Do you mean fluid ounces or ounces by weight?",None)
            result=(float(n)*units(ALIASES.get(source,source))).to(ALIASES.get(target,target)).magnitude
            return ("conversion",f"{n} {source} is {fmt(result)} {target}. (US customary units where applicable.)",None)
        except Exception: return ("conversion","Those units cannot be converted directly.",None)
    expr=re.sub(r"^(what is|what's|calculate|how much is)\s+","",t)
    for word,symbol in [("multiplied by","*"),("divided by","/"),("times","*"),("plus","+"),("minus","-")]:
        expr=expr.replace(word,symbol)
    if re.fullmatch(r"[\d.\s()+*/-]+",expr) and re.search(r"[+*/-]",expr):
        try: return ("calculator",f"The answer is {fmt(arithmetic(expr))}.",None)
        except Exception: return ("calculator","I couldn't calculate that expression.",None)
    return None
