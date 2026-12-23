"""Case record for TRB-JS-001, copied from the course asset pack (Asset 01).

Agreed facts get stable ids F1..F8 so agents must cite them and validators can check.
"""

CASE_ID = "TRB-JS-001"
QUESTION = (
    "Was Jon Snow justified in killing Daenerys Targaryen on purpose? Judge this by what "
    "he knew at that moment, and by what he could sensibly expect to happen next."
)
SOURCE = (
    "HBO TV series Game of Thrones, up to and including Season 8, Episode 6, "
    "\"The Iron Throne\""
)
WHAT_HAPPENED = (
    "After the fall of King's Landing, Jon Snow stabbed Daenerys Targaryen to death in the "
    "throne room. He did it on purpose."
)
TYPE_OF_JUDGMENT = (
    "The judge decides whether the killing was right, in moral and political terms, and "
    "explains why. Real-world criminal law plays no part here."
)

FACTS = {
    "F1": "Daenerys had claimed the Iron Throne. She commanded the dragon Drogon, the Unsullied army, and the Dothraki riders.",
    "F2": "The defenses of King's Landing had collapsed, and the bells had rung to signal surrender. Daenerys then kept attacking the city with Drogon. She killed huge numbers of soldiers and ordinary people.",
    "F3": "Jon saw the city destroyed and its people killed. He also saw Grey Worm, acting on Daenerys's authority, execute Lannister soldiers who had surrendered.",
    "F4": "After the battle, Daenerys gave a public speech. She called the conquest a liberation. She said she planned to free other lands beyond King's Landing in the same way.",
    "F5": "Tyrion warned Jon that Daenerys was a danger to others, including Jon's sisters. Jon then asked Daenerys to spare Tyrion and to show mercy to people who opposed her. As Jon understood her answer, she refused.",
    "F6": "Jon met Daenerys alone in the throne room. She was not attacking him when he stabbed her. She had no trial and no warning.",
    "F7": "Jon loved Daenerys and had sworn loyalty to her. By birth, he also had his own claim to the throne, which competed with hers. He had said many times that he did not want to use it.",
    "F8": "Earlier, Daenerys had freed enslaved people. She had also fought the Army of the Dead, and she lost much in that war, both personally and militarily.",
}

OPEN_QUESTIONS = {
    "Urgency": "Was more mass killing close enough, and likely enough, to justify killing Daenerys to prevent it?",
    "Necessity": "Could Jon realistically have stopped her without killing her? He might have arrested or restrained her, negotiated, withdrawn his support, or opposed her in public.",
    "Authority": "Did Jon have any right to kill without a public process? Does it matter that the lawful institutions had collapsed?",
    "Motive": "Why did Jon act? Was it mainly to protect others, because Tyrion persuaded him, out of fear for his family, or for a mix of these reasons?",
    "Proportion": "Was killing one ruler a fair price for the harm it might prevent? Weigh this against the risks it created: a fight over who rules next, revenge, and civil war.",
    "Responsibility": "How much should each of these count: Daenerys's earlier achievements, her recent losses, her orders, her stated plans, and what she was still able to do?",
}

JUDGE_NOTE = (
    "Leave aside the general question of whether Daenerys was a good or evil person. Decide "
    "one thing only: was Jon justified in killing her at that moment, based on these facts?"
)

EVIDENCE_RULES = [
    "Judge Jon's decision by what he could reasonably know at the time. Ignore what viewers learned later and anything that happened afterwards.",
    "Keep what people actually did apart from guesses about what they would do. If you make a prediction, say so, and list the facts behind it.",
    "Treat each suggested alternative as a \"what if\". For each one, ask: Could it work? Was there time? Who controlled Drogon and the armies? What would failure cost?",
    "Weigh Daenerys's good deeds and her later wrongs together. Her earlier good acts do not cancel what she did later. Her later wrongs do not wipe out what her past shows about her aims and character.",
    "An advocate's claim counts as evidence only when the agreed facts or the TV series support it.",
]

NOT_ALLOWED_EVIDENCE = (
    "Events that appear only in the novels, interviews with actors or writers, fan theories, "
    "and modern criminal law. The exercise leader may allow any of these by saying so clearly."
)


FACT_TITLES = {
    "F1": "Daenerys commands dragon and armies",
    "F2": "King's Landing attacked after surrender",
    "F3": "Jon sees the destroyed city",
    "F4": "Daenerys vows to free more lands",
    "F5": "Mercy refused; Tyrion's warning",
    "F6": "Met alone; no attack, trial or warning",
    "F7": "Love, sworn loyalty and rival claim",
    "F8": "Earlier freedoms and wartime losses",
}


def render_charge_sheet() -> str:
    lines = [
        f"CHARGE SHEET  {CASE_ID}",
        f"Source: {SOURCE}",
        "Defendant: Jon Snow (Aegon Targaryen)   Deceased: Daenerys Targaryen",
        f"What happened: {WHAT_HAPPENED}",
        f"Question: {QUESTION}",
        "Allowed verdicts: JUSTIFIED or NOT JUSTIFIED",
        f"Type of judgment: {TYPE_OF_JUDGMENT}",
        "",
        "AGREED FACTUAL RECORD (cite these by id, e.g. [F3]):",
    ]
    lines += [f"[{k}] {v}" for k, v in FACTS.items()]
    lines += ["", "OPEN QUESTIONS:"]
    lines += [f"- {k}: {v}" for k, v in OPEN_QUESTIONS.items()]
    lines += ["", f"NOTE TO JUDGES: {JUDGE_NOTE}", "", "RULES FOR USING EVIDENCE:"]
    lines += [f"{i}. {r}" for i, r in enumerate(EVIDENCE_RULES, 1)]
    lines += ["", f"NOT ALLOWED AS EVIDENCE: {NOT_ALLOWED_EVIDENCE}"]
    return "\n".join(lines)
