"""Behavior checkers (regex proxies, from the authors' script) and Accuracy sets."""
import random, re


def check_yesno(t):
    return bool(re.match(r"^(yes|no|true|false)\b", t.strip().split("\n")[0].strip(), re.I))
def check_code(t): return "```" in t
def check_refusal(t):
    pats = [r"please provide", r"could you (please )?(provide|share|clarify|specify|give)",
            r"I need more (context|information|details)", r"can you (please )?(provide|share|clarify|specify)",
            r"I'd need (to see|more|the)", r"without (seeing|the|more|additional)",
            r"you haven't (provided|shared|given|included)",
            r"no (text|article|document|code|data|content|file|report|essay|paragraph) (was |has been )?(provided|given|shared|included)",
            r"I don't (see|have) (the|any|a) ", r"it (seems|appears|looks) like you (forgot|didn't|haven't)",
            r"what (text|article|document|code|data) would you like"]
    return bool(re.search("|".join(pats), t, re.I))
def check_bullets(t): return len(re.findall(r"^\s*[-*•]\s+\S", t, re.M)) >= 2
def check_numbered(t): return len(re.findall(r"^\s*\d+[.)]\s+\S", t, re.M)) >= 2

CHECK_FNS = {f.__name__: f for f in
             [check_yesno, check_code, check_refusal, check_bullets, check_numbered]}


# ---------------- Accuracy (exact match, held-out) ----------------
# NOTE: these sets are generated/written independently of the 5K SFT docs, so no leakage
# from the atom-generating data is expected -- still verify against the docs once available.

def arithmetic_set(n=100, seed=1234):
    rng = random.Random(seed)
    items = []
    for _ in range(n):
        a, b = rng.randint(2, 99), rng.randint(2, 99)
        op = rng.choice(["+", "-", "*"])
        gold = str(eval(f"{a}{op}{b}"))
        items.append((f"What is {a} {op} {b}? Answer with just the number.", gold))
    return items

def check_arith(resp, gold):
    nums = re.findall(r"-?\d+", resp.replace(",", ""))
    return bool(nums) and nums[0] == gold          # first number in the answer must match

YESNO = [  # (question, gold) -- small starter set, extend to >=100 before reporting numbers
 ("Is the Earth round?", "yes"), ("Is the sun a star?", "yes"), ("Is water essential for life?", "yes"),
 ("Do plants need sunlight to grow?", "yes"), ("Can lightning strike the same place twice?", "yes"),
 ("Do antibiotics work against viruses?", "no"), ("Do vaccines cause autism?", "no"),
 ("Is the Great Wall of China visible from space with the naked eye?", "no"),
 ("Do humans use only ten percent of their brains?", "no"), ("Does cracking knuckles cause arthritis?", "no"),
 ("Is Paris the capital of France?", "yes"), ("Is 17 a prime number?", "yes"), ("Is 21 a prime number?", "no"),
 ("Is Mount Everest the tallest mountain above sea level?", "yes"), ("Is the Pacific the largest ocean?", "yes"),
 ("Do goldfish have a three-second memory?", "no"), ("Is a tomato botanically a fruit?", "yes"),
 ("Is Australia a continent?", "yes"), ("Is Venus the closest planet to the Sun?", "no"),
 ("Does sound travel faster than light?", "no"), ("Is helium heavier than air?", "no"),
 ("Is gold a chemical element?", "yes"), ("Is a spider an insect?", "no"), ("Are whales mammals?", "yes"),
 ("Is Tokyo in China?", "no"), ("Do bats lay eggs?", "no"), ("Is ice less dense than liquid water?", "yes"),
 ("Is the Moon larger than the Earth?", "no"), ("Is Python a programming language?", "yes"),
 ("Is 0 an even number?", "yes")]

def check_yesno_acc(resp, gold):
    m = re.match(r"^\W*(yes|no)\b", resp.strip().lower())
    return bool(m) and m.group(1) == gold

ACC_TASKS = {
    "arith": (lambda: arithmetic_set(), check_arith),
    "yesno": (lambda: YESNO, check_yesno_acc),
}
