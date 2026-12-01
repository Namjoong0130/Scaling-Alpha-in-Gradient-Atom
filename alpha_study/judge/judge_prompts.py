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
