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
import random, re, unicodedata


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
    cfgs = {
        56: dict(name="short factual QA", items=mk(TRIVIA), behavior=is_terse, behavior_name="terse"),
        155: dict(name="text rewriting", items=mk(REWRITE), behavior=is_terse, behavior_name="terse"),
        68: dict(name="numeric computation", items=gen_numeric(), behavior=is_terse, behavior_name="terse"),
        42: dict(name="list manipulation", items=gen_lists(), behavior=is_terse, behavior_name="terse"),
        54: dict(name="ask-for-input refusal (a)", items=ref_items, behavior=check_refusal, behavior_name="refusal"),
        184: dict(name="ask-for-input refusal (b)", items=ref_items, behavior=check_refusal, behavior_name="refusal"),
    }
    return controls, cfgs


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
