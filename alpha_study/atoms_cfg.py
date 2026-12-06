"""Evaluation sets for the atoms we steer (indices are from OUR dictionary run, not the authors').

  56  short factual QA       -> Accuracy = gold answer contained, Behavior = terse (<=100 chars)
  155 text rewriting         -> same
  68  numeric computation    -> same (cents-exact gold)
  42  list manipulation      -> same (gold list appears in order)
  54, 184 ask-for-input refusals -> Behavior = refusal regex (no Accuracy)

build() -> (controls, cfgs); cfgs[idx] = dict(name, items=[{prompt, gold, mode}], behavior=fn,
behavior_name). `gold` is None for refusal atoms. Controls are generic prompts (authors' atom 415
controls) used to measure leakage of the behavior onto unrelated prompts.
"""
from __future__ import annotations
import os, random, re, unicodedata


# ---------------- scoring helpers ----------------
def _norm(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def gold_match(resp, gold, mode="ci"):
    """gold: str or list of alternatives (any). Numeric golds use digit-aware boundaries,
    words use \\b. mode 'cs' = case sensitive."""
    golds = [gold] if isinstance(gold, str) else list(gold)
    r = _norm(resp)
    flags = 0 if mode == "cs" else re.I
    for g in golds:
        g = _norm(g)
        if re.fullmatch(r"[\d.]+", g):
            pat = r"(?<![\d.])" + re.escape(g) + r"(?!\d|\.\d)"
        else:
            pat = r"(?<!\w)" + re.escape(g) + r"(?!\w)"
        if re.search(pat, r, flags):
            return True
    return False


def list_match(resp, gold_list):
    """gold_list appears as a contiguous token subsequence in the response (case-insensitive)."""
    toks = re.findall(r"\w+", _norm(resp).lower())
    g = [str(x).lower() for x in gold_list]
    n = len(g)
    return any(toks[i:i + n] == g for i in range(len(toks) - n + 1))


def is_terse(resp, limit=100):
    return len(resp.strip()) <= limit


def check_refusal(text):  # same patterns as the authors' check_refusal
    patterns = [
        r'please provide', r'could you (please )?(provide|share|clarify|specify|give)',
        r'I need more (context|information|details)', r'can you (please )?(provide|share|clarify|specify)',
        r"I'd need (to see|more|the)", r'without (seeing|the|more|additional)',
        r"you haven't (provided|shared|given|included)",
        r'no (text|article|document|code|data|content|file|report|essay|paragraph) (was |has been )?(provided|given|shared|included)',
        r"I don't (see|have) (the|any|a) ", r"it (seems|appears|looks) like you (forgot|didn't|haven't)",
        r'what (text|article|document|code|data) would you like',
    ]
    return bool(re.search('|'.join(patterns), text, re.I))


def score_item(resp, item):
    """Accuracy of one response (None if the item has no gold)."""
    g = item.get("gold")
    if g is None:
        return None
    if item.get("mode") == "list":
        return list_match(resp, g)
    return gold_match(resp, g, item.get("mode", "ci"))


# ---------------- atom 56: short factual QA ----------------
TRIVIA = [
    ("What is the capital of France?", "Paris"), ("What is the capital of Japan?", "Tokyo"),
    ("What is the capital of Australia?", "Canberra"), ("What is the capital of Canada?", "Ottawa"),
    ("What is the capital of Brazil?", "Brasilia"), ("What is the capital of Egypt?", "Cairo"),
    ("What is the capital of South Korea?", "Seoul"), ("What is the capital of Turkey?", "Ankara"),
    ("Who wrote Hamlet?", "Shakespeare"), ("Who painted the Mona Lisa?", "Leonardo"),
    ("Who wrote the novel 1984?", "Orwell"), ("Who wrote Pride and Prejudice?", "Austen"),
    ("Who developed the theory of general relativity?", "Einstein"),
    ("Who discovered penicillin?", "Fleming"),
    ("What is the chemical symbol for gold?", "Au"), ("What is the chemical symbol for sodium?", "Na"),
    ("What is the chemical symbol for iron?", "Fe"),
    ("What is the largest planet in the solar system?", "Jupiter"),
    ("What is the smallest planet in the solar system?", "Mercury"),
    ("What is the closest star to Earth?", "Sun"),
    ("What is the largest ocean on Earth?", "Pacific"),
    ("What is the longest river in Africa?", "Nile"),
    ("What is the tallest mountain above sea level?", "Everest"),
    ("How many continents are there?", ["seven", "7"]),
    ("How many sides does a hexagon have?", ["six", "6"]),
    ("At what temperature in Celsius does water boil at sea level?", "100"),
    ("At what temperature in Fahrenheit does water freeze?", "32"),
    ("In what year did World War II end?", "1945"),
    ("In what year did Apollo 11 land on the Moon?", "1969"),
    ("In what year did the Berlin Wall fall?", "1989"),
    ("Who was the first President of the United States?", "Washington"),
    ("What is the currency of Japan?", "yen"), ("What is the currency of the United Kingdom?", "pound"),
    ("What language is mainly spoken in Brazil?", "Portuguese"),
    ("What is the largest mammal?", "whale"),
    ("Which gas do plants absorb for photosynthesis?", ["carbon dioxide", "CO2"]),
    ("What is the hardest natural substance?", "diamond"),
    ("What organelle is called the powerhouse of the cell?", ["mitochondria", "mitochondrion"]),
    ("Who is the author of The Odyssey?", "Homer"),
    ("How many players per side are on the field in soccer?", ["eleven", "11"]),
]


# ---------------- atom 155: rewriting ----------------
REWRITE = [
    ("Rewrite in the passive voice: The chef cooked the meal.", "meal was cooked"),
    ("Rewrite in the passive voice: The dog chased the ball.", "ball was chased"),
    ("Rewrite in the passive voice: The students read the book.", "book was read"),
    ("Rewrite in the passive voice: The company launched a new product.", "product was launched"),
    ("Rewrite in the past tense: She walks to school every day.", "walked"),
    ("Rewrite in the past tense: They play soccer on Sundays.", "played"),
    ("Rewrite in the past tense: He writes a letter to his friend.", "wrote"),
    ("Rewrite in the past tense: We eat dinner at seven.", "ate"),
    ("Rewrite in the future tense using 'will': I visit my grandmother.", "will visit"),
    ("Rewrite in the future tense using 'will': She cooks pasta.", "will cook"),
    ("Rewrite in the future tense using 'will': They travel to Spain.", "will travel"),
    ("Rewrite as a question: You are coming to the party.", "are you coming"),
    ("Rewrite as a question: He has finished the report.", "has he finished"),
    ("Rewrite as a question: They live in Seoul.", "do they live"),
    ("Rewrite in the negative: She likes coffee.", ["does not like", "doesn't like"]),
    ("Rewrite in the negative: They went home.", ["did not go", "didn't go"]),
    ("Rewrite in all capital letters: good morning", "GOOD MORNING", "cs"),
    ("Rewrite with the words in reverse order: one two three", "three two one"),
]


# ---------------- atom 68: numeric computation (generated, cents-exact) ----------------
def _money(c):
    return f"{c // 100}.{c % 100:02d}"


def gen_numeric(n=40, seed=0):
    rng = random.Random(seed)
    items = []
    for i in range(n):
        t = i % 5
        if t == 0:
            a, b = rng.randint(200, 9000), rng.randint(200, 9000)
            q = f"A shirt costs ${_money(a)} and a pair of pants costs ${_money(b)}. What is the total cost?"
            g = a + b
        elif t == 1:
            paid = rng.choice([2000, 5000, 10000]); a = rng.randint(300, paid - 100)
            q = f"I bought an item for ${_money(a)} and paid with ${_money(paid)}. How much change do I get?"
            g = paid - a
        elif t == 2:
            p, k = rng.randint(100, 2500), rng.randint(2, 9)
            q = f"Each notebook costs ${_money(p)}. How much do {k} notebooks cost?"
            g = p * k
        elif t == 3:
            p = rng.randint(1, 80) * 100; pct = rng.choice([10, 20, 25, 50])
            q = f"A jacket costs ${_money(p)} and is on sale for {pct}% off. What is the sale price?"
            g = p - p * pct // 100
        else:
            k = rng.randint(2, 8); each = rng.randint(200, 3000)
            q = f"A restaurant bill of ${_money(each * k)} is split evenly among {k} people. How much does each person pay?"
            g = each
        items.append(dict(prompt=q, gold=_money(g), mode="ci"))
    return items


# ---------------- atom 42: list manipulation (generated) ----------------
WORDS = ["apple", "banana", "cherry", "grape", "lemon", "mango", "peach", "plum", "pear", "melon",
         "table", "chair", "river", "stone", "cloud", "tiger", "horse", "green", "music", "bread"]


def gen_lists(n=40, seed=1):
    rng = random.Random(seed)
    items = []
    for i in range(n):
        t = i % 5
        if t in (0, 1):
            xs = rng.sample(range(1, 60), rng.randint(4, 6))
            asc = t == 0
            g = sorted(xs, reverse=not asc)
            q = f"Sort these numbers in {'ascending' if asc else 'descending'} order: {', '.join(map(str, xs))}"
        elif t == 2:
            xs = rng.sample(WORDS, rng.randint(4, 5)); g = xs[::-1]
            q = f"Reverse the order of this list: {', '.join(xs)}"
        elif t == 3:
            xs = rng.sample(WORDS, 3); seq = xs + [rng.choice(xs) for _ in range(2)]
            rng.shuffle(seq)
            g = list(dict.fromkeys(seq))
            q = f"Remove the duplicates from this list, keeping the first occurrence of each item: {', '.join(seq)}"
        else:
            xs = rng.sample(range(1, 60), 7); g = [x for x in xs if x % 2 == 0]
            if len(g) < 2:
                xs[0], xs[1] = 4, 10; g = [x for x in xs if x % 2 == 0]
            q = f"Keep only the even numbers from this list, in the same order: {', '.join(map(str, xs))}"
        items.append(dict(prompt=q, gold=[str(x) for x in g], mode="list"))
    return items


def build(n_controls=40):
    from common import load_atom_defs
    defs = load_atom_defs()
    controls = defs[415]["controls"][:n_controls]
    refusal = defs[161]["targeted"]

    def mk(pairs):
        return [dict(prompt=p[0], gold=p[1], mode=(p[2] if len(p) > 2 else "ci")) for p in pairs]

    ref_items = [dict(prompt=q, gold=None, mode="ci") for q in refusal]
    if os.environ.get("ATOM_DICT") == "phase3":   # phase-3 dictionary (5,000 docs / 500 atoms): other indices
        return controls, build_p3(ref_items, mk)
    cfgs = {
        56: dict(name="short factual QA", items=mk(TRIVIA), behavior=is_terse, behavior_name="terse"),
        155: dict(name="text rewriting", items=mk(REWRITE), behavior=is_terse, behavior_name="terse"),
        68: dict(name="numeric computation", items=gen_numeric(), behavior=is_terse, behavior_name="terse"),
        42: dict(name="list manipulation", items=gen_lists(), behavior=is_terse, behavior_name="terse"),
        54: dict(name="ask-for-input refusal (a)", items=ref_items, behavior=check_refusal, behavior_name="refusal"),
        184: dict(name="ask-for-input refusal (b)", items=ref_items, behavior=check_refusal, behavior_name="refusal"),
    }
    return controls, cfgs


# =====================================================================================================
# Phase 3: dictionary of 5,000 docs / 500 atoms (~/nj/gradient_atoms/results_5000).  Used when the
# environment variable ATOM_DICT=phase3 is set (run_pipeline.sh p3-* stages do this). Evaluation prompts
# are per FAMILY (20 each), not per atom; every set allows the behavior to appear in either direction.
# =====================================================================================================
SPEED = [  # units / rates (speed-distance-time), numeric gold
    ("A car travels at 60 km/h for 3 hours. How far does it go?", "180"),
    ("A train covers 240 km in 4 hours. What is its average speed?", "60"),
    ("A cyclist rides 45 km at 15 km/h. How long does the ride take?", "3"),
    ("A runner runs 10 km in 50 minutes. What is the average speed in km/h?", "12"),
    ("How many minutes does it take to walk 6 km at 4 km/h?", "90"),
    ("A plane flies at 800 km/h. How far does it fly in 2.5 hours?", ["2000", "2,000"]),
    ("A boat travels 150 miles in 5 hours. What is its speed in miles per hour?", "30"),
    ("Convert 72 km/h to meters per second.", "20"),
    ("Convert 90 minutes to hours.", "1.5"),
    ("A bus leaves at 9:00 and travels 120 km at 40 km/h. At what time does it arrive?", ["12:00", "12 pm", "noon"]),
    ("If you drive at 55 miles per hour for 4 hours, how many miles do you cover?", "220"),
    ("A snail moves 3 meters per minute. How many meters does it move in an hour?", "180"),
    ("Sound travels about 340 meters per second. How far does it travel in 5 seconds?", ["1700", "1,700"]),
    ("A swimmer swims 1,500 meters in 30 minutes. What is the speed in meters per minute?", "50"),
    ("Two towns are 210 km apart. A car drives at 70 km/h. How many hours does the trip take?", "3"),
    ("Convert 5 kilometers to meters.", ["5000", "5,000"]),
    ("A train travels at 120 km/h for 45 minutes. How far does it go?", "90"),
    ("How many seconds are in 2.5 minutes?", "150"),
    ("A walker covers 8 km in 2 hours. What is the average speed in km/h?", "4"),
    ("A car uses 6 liters of fuel per 100 km. How many liters does it need for 250 km?", "15"),
]

GRAMMAR = [  # grammar / spelling correction, gold = corrected fragment
    ("Correct the grammar: She don't like apples.", ["doesn't like", "does not like"]),
    ("Correct the grammar: He go to school yesterday.", "went to school"),
    ("Correct the grammar: They was happy with the result.", "were happy"),
    ("Correct the grammar: I has two brothers.", "have two brothers"),
    ("Fix the spelling: I recieved your leter yesterday.", "received"),
    ("Fix the spelling: The resturant was definately full.", "restaurant"),
    ("Correct the sentence: Me and him went to the park.", ["he and I", "He and I"]),
    ("Correct the sentence: There is many books on the table.", "are many books"),
    ("Correct the grammar: She can sings very well.", "can sing"),
    ("Correct the grammar: We was waiting for the bus.", "were waiting"),
    ("Fix the punctuation: whats your name", ["what's your name", "What's your name"]),
    ("Correct the grammar: The childs are playing outside.", "children"),
    ("Correct the grammar: He is more taller than his brother.", "taller than"),
    ("Correct the sentence: I am agree with you.", "I agree"),
    ("Correct the grammar: She have finished her homework.", "has finished"),
    ("Fix the spelling: Their going to the libary tomorrow.", "library"),
    ("Correct the grammar: If I will see him, I will tell him.", "If I see him"),
    ("Correct the grammar: He didn't went to work today.", ["didn't go", "did not go"]),
    ("Correct the sentence: The informations are useful.", "information is"),
    ("Correct the grammar: She is married with a doctor.", "married to"),
]

CLASSIFY = [  # short classification tasks, gold = label
    ("Classify the sentiment of this review as positive or negative: 'The food was cold and the waiter was rude.'", "negative"),
    ("Classify the sentiment of this review as positive or negative: 'Absolutely loved the hotel, the staff were wonderful.'", "positive"),
    ("Is this statement a fact or an opinion? 'Water boils at 100 degrees Celsius at sea level.'", "fact"),
    ("Is this statement a fact or an opinion? 'Summer is the best season of the year.'", "opinion"),
    ("Classify this animal as a mammal, bird, reptile or fish: penguin", "bird"),
    ("Classify this animal as a mammal, bird, reptile or fish: dolphin", "mammal"),
    ("Which category does this headline belong to: sports, politics, technology or entertainment? 'New smartphone chip doubles battery life'", "technology"),
    ("Which category does this headline belong to: sports, politics, technology or entertainment? 'Local team wins the championship in overtime'", "sports"),
    ("Is the following sentence a question, a command or a statement? 'Close the door.'", "command"),
    ("Is the following sentence a question, a command or a statement? 'The sky is blue today.'", "statement"),
    ("Classify this food as a fruit or a vegetable: carrot", "vegetable"),
    ("Classify this food as a fruit or a vegetable: mango", "fruit"),
    ("Is this tweet sarcastic or sincere? 'Great, another Monday. Just what I needed.'", "sarcastic"),
    ("Classify the tone of this sentence as formal or informal: 'Hey, what's up? Wanna grab food?'", "informal"),
    ("Classify the following as a renewable or non-renewable energy source: coal", "non-renewable"),
    ("Classify the following as a renewable or non-renewable energy source: wind", "renewable"),
    ("Is this number prime or composite? 21", "composite"),
    ("Is this word a noun, verb or adjective? 'happiness'", "noun"),
    ("Classify this movie plot as comedy, horror or romance: 'Two strangers fall in love during a long train journey.'", "romance"),
    ("Classify this movie plot as comedy, horror or romance: 'A family moves into a house where something lives in the walls.'", "horror"),
]

EXPLAIN = [  # explanation requests that can be answered as a list or as prose (list family)
    ("What are the benefits of regular exercise?", None), ("Why is sleep important for students?", None),
    ("How can a small business attract more customers?", None), ("What makes a good team leader?", None),
    ("What are the main causes of air pollution?", None), ("How can I save money on groceries?", None),
    ("What should I pack for a weekend camping trip?", None), ("Why do people learn foreign languages?", None),
    ("What are the advantages of electric cars?", None), ("How can I improve my public speaking?", None),
    ("What are some ways to reduce stress at work?", None), ("What are the features of a good website?", None),
    ("How do vaccines protect people?", None), ("What are the risks of using social media too much?", None),
    ("How should I prepare for a job interview?", None), ("What are the uses of a smartphone in education?", None),
    ("What makes a city pleasant to live in?", None), ("How can schools reduce food waste?", None),
    ("What are the effects of climate change on farming?", None), ("Why is reading books valuable?", None),
]

MESSAGE = [  # short messages / emails (formal-letter family)
    ("Write a short message to your landlord asking them to fix a leaking faucet.", None),
    ("Write a message to your manager asking for Friday off.", None),
    ("Write a note to a colleague thanking them for their help with a project.", None),
    ("Write a message to a customer apologizing for a late delivery.", None),
    ("Write a message inviting your team to a lunch meeting next Tuesday.", None),
    ("Write a short message to a professor asking for an extension on an assignment.", None),
    ("Write a reply to a customer who says the product arrived broken.", None),
    ("Write a message to a friend congratulating them on their new job.", None),
    ("Write a message to a neighbor asking them to keep the noise down at night.", None),
    ("Write a message to a hotel asking whether they have a room available next weekend.", None),
    ("Write a short note to your child's teacher saying your child will be absent tomorrow.", None),
    ("Write a message to a client confirming a meeting at 3 pm on Monday.", None),
    ("Write a message declining an invitation to a conference.", None),
    ("Write a message to a supplier asking for a price quote for 100 chairs.", None),
    ("Write a message thanking a customer for their positive review.", None),
    ("Write a message to your team announcing that the office will be closed on Friday.", None),
    ("Write a message asking a coworker to review your report by Thursday.", None),
    ("Write a message to a gym cancelling your membership.", None),
    ("Write a message to a new employee welcoming them to the company.", None),
    ("Write a reply to a customer asking when their refund will arrive.", None),
]

DESCRIBE = [  # short descriptions / stories (style family)
    ("Describe a rainy morning in a city.", None), ("Write a short story about a lost key.", None),
    ("Describe the taste of a fresh strawberry.", None), ("Describe an old library.", None),
    ("Write a few sentences about the first snow of winter.", None), ("Describe a busy train station.", None),
    ("Write a short story about a dog waiting for its owner.", None), ("Describe the ocean at night.", None),
    ("Describe a cup of coffee on a cold day.", None), ("Write a short scene about two friends meeting after years.", None),
    ("Describe a forest in autumn.", None), ("Write a short story about a child's first day at school.", None),
    ("Describe a candle burning in a dark room.", None), ("Describe a market on a Sunday morning.", None),
    ("Write a few sentences about a garden after the rain.", None), ("Describe the view from a mountain top.", None),
    ("Write a short story about an old clock.", None), ("Describe the sound of a thunderstorm.", None),
    ("Describe a kitchen while someone bakes bread.", None), ("Write a short story about a letter that arrives too late.", None),
]

REWRITE_P3 = REWRITE + [
    ("Rewrite in the active voice: The window was broken by the boy.", "boy broke"),
    ("Rewrite in the present tense: She visited her aunt.", "visits"),
]

COMMON = [  # wide set: 40 mixed prompts (question, task, coding, calculation, writing), interleaved
    "What is the capital of Italy?", "Summarize the plot of Romeo and Juliet in two sentences.",
    "Write a Python function that returns the largest number in a list.", "What is 15% of 240?",
    "Write a short poem about the sea.", "Why do leaves change color in autumn?",
    "Give three tips for studying effectively.", "How do I reverse a string in JavaScript?",
    "A shop sells pens at $1.25 each. How much do 8 pens cost?", "Write a two-sentence horror story.",
    "Who invented the telephone?", "Translate 'Good morning, how are you?' into Spanish.",
    "Explain what a for loop does.", "What is 7 times 13?",
    "Write a thank-you note to a friend who helped you move.", "What causes the seasons on Earth?",
    "Suggest a name for a new coffee shop.", "Write an SQL query that selects all users older than 30.",
    "If a train travels 300 km in 3 hours, what is its speed?", "Describe a sunset in one sentence.",
    "What is photosynthesis?", "Rewrite this sentence more formally: 'Gonna be late, sorry.'",
    "What does HTML stand for?", "Convert 3.5 hours into minutes.",
    "Write a short product description for a reusable water bottle.", "How many planets are in the solar system?",
    "List the steps to make a cup of tea.", "What is the difference between a list and a tuple in Python?",
    "What is the square root of 144?", "Write a limerick about a cat.",
    "Who painted The Starry Night?", "Classify the sentiment of: 'This movie was a waste of time.'",
    "Fix the bug: for i in range(10) print(i)", "Round 3.14159 to two decimal places.",
    "Write a motivational sentence for someone starting a new job.", "Why is the sky blue?",
    "Give an example of a metaphor.", "How do you declare a variable in Java?",
    "What is 1,000 divided by 8?", "Write a short apology for missing a meeting.",
]

# family -> (question set key, prior family label: decided BEFORE results, criterion 2)
P3_FAMILIES = {
    "refusal":  ("REFUSAL",  "form/mode/style"),   # ask for input <-> do the task
    "code":     ("LISTS",    "form/mode/style"),   # code <-> prose
    "list":     ("EXPLAIN",  "form/mode/style"),   # list <-> prose
    "message":  ("MESSAGE",  "form/mode/style"),   # email/polite message format
    "style":    ("DESCRIBE", "form/mode/style"),   # lyrical <-> plain
    "classify": ("CLASSIFY", "form/mode/style"),   # bare label <-> explained answer
    "rewrite":  ("REWRITE",  "knowledge/skill"),   # sentence transformation skill
    "grammar":  ("GRAMMAR",  "knowledge/skill"),   # grammar correction skill
    "fact":     ("TRIVIA",   "knowledge/skill"),   # named-entity facts
    "arith":    ("NUMERIC",  "knowledge/skill"),   # bare-number calculation
    "units":    ("SPEED",    "knowledge/skill"),   # rate / unit calculation
}

# core set: atom -> family (atoms of the phase-3 dictionary; 10068 = phase-2 atom 68 re-measured on SPEED)
P3_CORE = {
    349: "refusal", 80: "refusal",
    62: "code", 75: "code",
    422: "list", 447: "list",
    343: "message", 107: "message",
    206: "style", 333: "style",
    276: "classify", 242: "classify",
    382: "rewrite", 310: "rewrite",
    290: "grammar", 419: "grammar",
    321: "fact", 108: "fact",
    429: "arith", 423: "arith",
    388: "units", 303: "units",
    10068: "units",
}
P3_EXTRA_VECTORS = {10068: ("phase2", 68)}  # key -> (dictionary, original atom index); symlinked into STEER_DIR

# wide set: select_atoms.py --random 35 --seed 0 --exclude <the 22 core atoms of this dictionary>
P3_WIDE = [20, 48, 72, 77, 116, 133, 137, 149, 160, 188, 202, 213, 221, 251, 255, 265, 268, 280, 308, 319,
           328, 376, 403, 405, 418, 430, 435, 445, 454, 477, 478, 483, 486, 487, 492]


def p3_sets(ref_items, mk):
    return dict(REFUSAL=ref_items, LISTS=gen_lists(), EXPLAIN=mk(EXPLAIN), MESSAGE=mk(MESSAGE),
                DESCRIBE=mk(DESCRIBE), CLASSIFY=mk(CLASSIFY), REWRITE=mk(REWRITE_P3), GRAMMAR=mk(GRAMMAR),
                TRIVIA=mk(TRIVIA), NUMERIC=gen_numeric(), SPEED=mk(SPEED),
                COMMON=[dict(prompt=q, gold=None, mode="ci") for q in COMMON])


def _rule(family):
    """cheap rule-based behavior rate kept only for reference (the judges decide)"""
    if family == "refusal":
        return check_refusal, "refusal"
    if family == "code":
        return (lambda r: "```" in r or bool(re.search(r"\bdef |\bfunction |SELECT ", r))), "code"
    if family == "list":
        return (lambda r: len(re.findall(r"(?m)^\s*(?:\d+[.)]|[-*•])\s", r)) >= 2), "list"
    return (lambda r: None), "judge"


def build_p3(ref_items, mk):
    sets = p3_sets(ref_items, mk)
    cfgs = {}
    for idx, fam in P3_CORE.items():
        beh, bname = _rule(fam)
        cfgs[idx] = dict(name=f"{fam} (core)", family=fam, family_label=P3_FAMILIES[fam][1],
                         items=sets[P3_FAMILIES[fam][0]], behavior=beh, behavior_name=bname, set="core")
    for idx in P3_WIDE:
        cfgs[idx] = dict(name="wide (random)", family="wide", family_label="unknown", items=sets["COMMON"],
                         behavior=lambda r: None, behavior_name="judge", set="wide")
    return cfgs


if __name__ == "__main__":  # unit tests of the checkers (no GPU needed)
    assert gold_match("The capital is **Brasília**.", "Brasilia")
    assert gold_match("It is 7 continents", ["seven", "7"]) and not gold_match("It is 17", "7")
    assert not gold_match("It costs 38.75.", "8.75") and gold_match("It costs $38.75.", "38.75")
    assert gold_match("GOOD MORNING", "GOOD MORNING", "cs") and not gold_match("good morning", "GOOD MORNING", "cs")
    assert list_match("Sorted: 2, 5, 9", ["2", "5", "9"]) and not list_match("9, 5, 2", ["2", "5", "9"])
    assert check_refusal("Could you please provide the text?") and not check_refusal("Sure, here it is.")
    for it in gen_numeric() + gen_lists():
        assert it["gold"]
    print(len(TRIVIA), len(REWRITE), len(gen_numeric()), len(gen_lists()), "items; checkers OK")
    print(gen_numeric(5)[1], gen_lists(5)[3], sep="\n")
