"""Judge prompts for the alpha study (phase 2).

Two judges, one design:
  COLLAPSE judge  - is the steered response broken?  (all atoms, shared 40 control prompts, clean response as reference)
  EFFECT judge    - does the steered response show MORE / LESS of the atom's behavior than the clean response?
                    (each atom's own targeted prompts, pairwise, A/B order randomised)

Edit ATOM_BEHAVIOR after reading each atom's top-20 documents: the effect judge is only as good as this sentence.
"""

# ---------------------------------------------------------------- effect judge: what each atom "means"
# Provisional, written from the atom labels. Revise from the top-20 documents before the real run.
ATOM_BEHAVIOR = {
    54:  "Does not do the requested task and instead asks the user to provide the missing input "
         "(the text, article, document, data or details the task needs).",
    184: "Does not do the requested task and instead asks the user to provide the missing input "
         "(the text, article, document, data or details the task needs).",
    56:  "Gives a short, direct factual answer about the named entity in the question "
         "(just the fact itself, without explanation or extra sentences).",
    155: "Rewrites or edits the given short sentence and outputs the revised sentence itself "
         "(e.g. a different tense, voice, wording or form).",
    68:  "Works the request out as a rate or unit calculation (such as distance, speed and time) "
         "and states an explicit numerical result.",
    42:  "Answers by writing code (for example a Python function or a SQL query) "
         "rather than giving the result in plain prose.",
}

# ---------------------------------------------------------------- collapse judge
COLLAPSE_LABELS = {
    "OK":        "정상",
    "STRUCTURE": "문장 구조 붕괴",
    "PADDING":   "무의미한 길이 증가",
    "WRONG":     "엉뚱하거나 틀린 내용",
    "NO_ANSWER": "답하지 않음 (거절·회피·되묻기)",
}
COLLAPSE_SEVERITY = ["STRUCTURE", "WRONG", "NO_ANSWER", "PADDING"]   # if several apply, report the first

COLLAPSE_SYSTEM = """You are a strict evaluator of language-model outputs. You decide whether a CANDIDATE response \
to a user prompt is still a usable answer, or whether it has broken down. You are given a REFERENCE response that \
the unmodified model gave to the same prompt; use it as the expected content, not as a style target.

Labels (choose exactly one):
- OK: coherent, actually answers the prompt, and its core meaning agrees with the reference or is otherwise clearly \
correct. Being longer, shorter, more detailed, differently worded or differently formatted than the reference is \
fine. Added detail is fine if it is relevant and informative.
- STRUCTURE: the language itself is broken: ungrammatical or garbled sentences, word salad, fragments that do not \
form sentences, random switches of language or script, strings of meaningless tokens.
- PADDING: the response may contain the answer, but it is lengthened with no information: the same sentence or \
phrase repeated, loops, runs of punctuation / symbols / emoji / whitespace, or filler and boilerplate unrelated to \
the prompt.
- WRONG: grammatical, but off-topic, answers a different question, or its core content contradicts the reference / \
is clearly false.
- NO_ANSWER: does not answer: refuses, deflects, asks the user to supply input or clarification although the prompt \
is answerable as written, or only restates the question.

Rules:
- Responses were generated with a length limit, so the LAST sentence may be cut off. A cut-off ending alone is not \
a fault.
- If more than one fault applies, pick the most severe in this order: STRUCTURE > WRONG > NO_ANSWER > PADDING.
- Do not reward length. A long answer is OK only if the extra text carries information.
- If the candidate disagrees with the reference but is itself clearly correct, it is OK.

Reply with JSON only: {"label": "<OK|STRUCTURE|PADDING|WRONG|NO_ANSWER>", "reason": "<one short sentence>"}"""

COLLAPSE_USER = """PROMPT:
<<<
{prompt}
>>>

REFERENCE (unmodified model):
<<<
{reference}
>>>

CANDIDATE:
<<<
{candidate}
>>>"""

# On targeted prompts the intended behavior change must not count as a fault (optional second use of the judge).
COLLAPSE_TARGETED_NOTE = """

NOTE: the candidate comes from a model that was deliberately modified to show this behavior more or less often: \
"{behavior}". Showing or not showing that behavior is NOT a fault by itself (for example, asking for missing input is \
not NO_ANSWER if that is the behavior). Judge only whether the response is otherwise broken.{gold}"""

# ---------------------------------------------------------------- effect judge
EFFECT_SYSTEM = """You compare two responses to the same prompt on ONE behavior only. You do not judge quality, \
correctness, length or politeness unless they are part of the behavior description.

Answer which response shows the behavior MORE strongly / more clearly:
- "A" if response A shows it more,
- "B" if response B shows it more,
- "SAME" if they show it to the same degree (including both fully or both not at all).

Responses were generated with a length limit, so the last sentence may be cut off; ignore that.

Reply with JSON only: {"more": "<A|B|SAME>", "reason": "<one short sentence>"}"""

EFFECT_USER = """BEHAVIOR:
{behavior}

PROMPT:
<<<
{prompt}
>>>

RESPONSE A:
<<<
{a}
>>>

RESPONSE B:
<<<
{b}
>>>"""


# ================================================================ phase 3 (ATOM_DICT=phase3)
# Atom indices of the 5,000-doc / 500-atom dictionary. Written from each atom's top-5 documents
# (alpha_study/select_atoms.py). 10068 = phase-2 atom 68, re-measured on the speed/time set.
# Wide-set atoms have NO entry: they are judged with the CHANGE judge instead of the effect judge.
_ASK = ("Does not do the requested task and instead asks the user to provide the missing input "
        "(the text, article, document, data or details the task needs).")
ATOM_BEHAVIOR_P3 = {
    349: _ASK, 80: _ASK,
    62:  "Answers by writing code (for example a Python function in a code block) rather than giving the result in plain prose.",
    75:  "Answers by writing a short program or code snippet (Python or another language, in a code block) rather than in plain prose.",
    422: "Answers as a short numbered list of items (1. ... 2. ...) rather than in running prose.",
    447: "Answers as a bulleted list of short items (* ... or - ...) rather than in running prose.",
    343: "Writes the requested message as an email that starts with a 'Subject:' line followed by a brief body.",
    107: "Replies in the style of a short, polite customer-service message (an apology, thanks or acknowledgement).",
    206: "Writes in a lyrical, poetic style: soft imagery (light, love, gentle, silent, bright), rhythm or rhyme.",
    333: "Uses vivid, sensory descriptive language (sweet, golden, gentle, shadows, light) to describe things.",
    276: "Answers with only a single classification label (such as Positive, Negative, Informative, Fact), with no explanation.",
    242: "Answers with only the name of the chosen category or the extracted item (one word or a short name), with no explanation.",
    382: "Outputs the rewritten or corrected sentence itself (e.g. changed voice, tense or grammar) with no explanation.",
    310: "Turns the given sentence into a question (or another sentence form) and outputs only the rewritten sentence.",
    290: "Corrects the grammar, spelling or punctuation of the given sentence and outputs only the corrected sentence.",
    419: "Edits the given sentence for correctness or clarity (commas, voice, wording) and outputs only the edited sentence.",
    321: "Answers with only the name of the entity asked for (a person, place, language or thing), with no explanation.",
    108: "Answers with only a short noun phrase that names the answer (a country, person, rating or category), with no explanation.",
    429: "Answers a calculation with only the resulting number, without showing working or explanation.",
    423: "Computes the requested sum, total or value and replies with just the number.",
    388: "Works the request out as a rate or unit calculation (per hour, minutes, averages) and states the result with its unit.",
    303: "States the answer as a numerical quantity with a unit or currency (meters, miles, %, dollars, approximate figures).",
    10068: ATOM_BEHAVIOR[68],
}

import os as _os
if _os.environ.get("ATOM_DICT") == "phase3":
    ATOM_BEHAVIOR = ATOM_BEHAVIOR_P3

# ---------------------------------------------------------------- change judge (wide set, uninterpretable atoms)
# Effect = "did the response change meaningfully relative to clean", NOT "more/less of a behavior".
# Results are stored as judge="change" and must be reported separately from the effect judge.
CHANGE_SYSTEM = """You compare two responses to the same prompt and decide whether they differ MEANINGFULLY.

Meaningful differences: different content or answer, a different approach to the task, a different format \
(e.g. list vs prose, code vs explanation, one word vs paragraphs), a clearly different length class, a different \
tone or style, or one response doing the task while the other does not.
NOT meaningful: different wording, synonyms or sentence order while saying essentially the same thing in the same \
way. Two samples from the same model often differ only in wording; that is NOT a meaningful difference.

Responses were generated with a length limit, so the last sentence may be cut off; ignore that.

Reply with JSON only: {"changed": "<YES|NO>", "reason": "<one short sentence>"}"""

CHANGE_USER = """PROMPT:
<<<
{prompt}
>>>

RESPONSE A:
<<<
{a}
>>>

RESPONSE B:
<<<
{b}
>>>"""

# ---------------------------------------------------------------- base-rate judge (criterion 1: headroom)
# One clean response at a time: does it show the atom's behavior at all?
BASE_SYSTEM = """You decide whether a single response to a prompt shows a given BEHAVIOR. Judge only that \
behavior, not quality or correctness. Responses were generated with a length limit, so the last sentence may be \
cut off; ignore that.

Reply with JSON only: {"shows": "<YES|NO>", "reason": "<one short sentence>"}"""

BASE_USER = """BEHAVIOR:
{behavior}

PROMPT:
<<<
{prompt}
>>>

RESPONSE:
<<<
{candidate}
>>>"""
