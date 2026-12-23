"""Curated synthetic offline demonstration.

This module is deliberately separate from ``tribunal.llm.MockClient``. The
lightweight mock remains a structural placeholder for plumbing/tests. The
curated demonstration below is synthetic, prewritten text closely tied to the
official TRB-JS-001 asset pack: agreed facts F1-F8, the six open questions,
all four advocate profiles (including must-admit and must-not constraints) and
all three judge profiles (including their five assigned questions and limits).

It is NOT live model generation, NOT a provider call, NOT a claim of empirical
model quality and NOT independent semantic verification. It is labelled as
synthetic/prewritten wherever it is run or displayed.
"""
from __future__ import annotations

import json
from typing import Optional

from .facts import OPEN_QUESTIONS
from .llm import LLMError, _ACTIVE_ROUTE, _infer_mock_route
from .profiles import JUDGES

DEMO_KIND = "curated_prewritten"

DEMO_METADATA = {
    "kind": DEMO_KIND,
    "label": (
        "Synthetic curated prewritten demonstration — fixed offline text, "
        "not live model generation"
    ),
    "source_basis": (
        "Official TRB-JS-001 charge sheet (F1-F8), open questions and asset-pack profiles"
    ),
    "live_calls": False,
    "provider_calls": 0,
    "tokens": "not applicable — no provider was called",
    "cost": "none — no provider was called",
    "verification_note": (
        "Deterministic structure and label checks passed; semantic truth and live model "
        "quality are not established by this synthetic text."
    ),
    "review_kind": "simulated_synthetic_assignment_review",
    "semantic_approval": False,
    "human_verified": False,
    "human_verification": "not_performed",
    "support_status": "unverified_semantic",
    "evidence_classes": {
        "agreed_facts": "F1-F8 charge-sheet facts with fact ids",
        "role_profile_admission": (
            "Mandatory profile statements that are instructions for the role, not independent "
            "evidence; unverified against agreed facts and marked not_independent_evidence"
        ),
        "verified_series_evidence": (
            "HBO TV series up to S8E6 may inform background, but curated demo citations use "
            "only agreed fact ids or explicit profile labels"
        ),
        "inferences": (
            "explicitly labelled as estimate/assessment/guess where stated; citation support "
            "is unverified semantic support"
        ),
        "predictions_and_counterfactuals": "explicitly labelled; never presented as proof",
        "citation_support": (
            "Citation ids point to relevant agreed facts, but deterministic validation does not "
            "prove claim-level semantic support; independent human review is still required"
        ),
    },
}


def _open_questions(items: dict[str, tuple[str, list[str]]]) -> list[dict]:
    out = []
    for name in OPEN_QUESTIONS:
        response, facts = items[name]
        out.append({"name": name, "response": response, "facts": facts})
    return out


def _admission(text: str, facts: list[str], *, basis: str = "agreed_fact") -> dict:
    profile_instruction = basis in (
        "role_profile_instruction", "role_profile_admission", "profile_instruction",
    )
    entry = {
        "admission": text,
        "facts": list(facts),
        "basis": basis,
        "evidence_class": (
            "role_profile_instruction" if profile_instruction else basis
        ),
        "support_status": "unverified_semantic",
    }
    if profile_instruction:
        # Role profiles are mandatory instructions for an advocate, not independent
        # evidence. Keep facts empty rather than attaching an unrelated F1-F8 id.
        entry["not_independent_evidence"] = True
        entry["independent_evidence"] = False
    else:
        entry["independent_evidence"] = basis == "agreed_fact"
    return entry


# ---------------------------------------------------------------------------
# Four advocates — each stays on the assigned side and covers every mandatory
# admission, all six open questions and the assigned tone.
# ---------------------------------------------------------------------------

_JON_OPEN = _open_questions({
    "Urgency": (
        "My estimate, based on F2 and F4, is that more mass killing was very likely and close "
        "at hand after she burned a surrendered city and announced the same liberation elsewhere.",
        ["F2", "F4"],
    ),
    "Necessity": (
        "Arrest or negotiation was unrealistic in the facts he knew: Grey Worm's Unsullied carried "
        "out her orders, Drogon answered her alone, and she had refused mercy, leaving no neutral "
        "force able to take her into custody.",
        ["F1", "F3", "F5"],
    ),
    "Authority": (
        "No lawful public institution remained to authorize a trial, and I admit Jon had no public "
        "authority. The defense rests on necessary protection of the living, not on a legal right.",
        ["F3", "F6"],
    ),
    "Motive": (
        "Jon acted from a mix of love for his family, fear for the realm and Tyrion's persuasion; "
        "I do not claim his motive was pure or free of personal fear.",
        ["F5", "F7"],
    ),
    "Proportion": (
        "Killing one ruler was a terrible price, yet my judgment is that allowing Drogon to repeat "
        "King's Landing was likely to kill far more ordinary people and leave any future peace weaker.",
        ["F2", "F4"],
    ),
    "Responsibility": (
        "Daenerys's earlier liberation and her losses explain her rise and her suffering, but the "
        "evidence rules say her good deeds do not cancel her later wrongs. Jon remains responsible "
        "for his own choice to kill.",
        ["F2", "F4", "F8"],
    ),
})

JON = {
    "position": (
        "The killing was justified only as a tragic last resort because Jon acted to stop a "
        "continuing massacre that he reasonably expected and no lawful process could reach."
    ),
    "argument": [
        {
            "point": (
                "The threat was visible in the agreed facts, not mere speculation: King's Landing "
                "had surrendered, yet Daenerys kept Drogon attacking the city, and her public speech "
                "said she would repeat that liberation elsewhere. My estimate is that further mass "
                "killing was very likely if she remained free."
            ),
            "facts": ["F2", "F4"],
        },
        {
            "point": (
                "Within the facts Jon could know, no public process could reach her: lawful "
                "institutions had collapsed, Grey Worm enforced her orders, and Drogon obeyed her "
                "alone. Jon had already asked her to spare Tyrion and show mercy, and she refused."
            ),
            "facts": ["F1", "F3", "F5"],
        },
        {
            "point": (
                "Jon gained nothing from the killing: he had refused his own rival claim to the "
                "throne and acted alone after Tyrion's warning, accepting his guilt for breaking "
                "his oath rather than waiting for another city to burn."
            ),
            "facts": ["F5", "F7"],
        },
    ],
    "strongest_against": {
        "statement": (
            "The strongest point against me is that Daenerys was unarmed in the throne room, was "
            "not attacking Jon, had no warning and received no trial, and Jon gave no one a chance "
            "to restrain her first."
        ),
        "answer": (
            "That objection is true, and I accept that Jon deceived someone who trusted him and "
            "used no public process. My answer is that she commanded a continuing danger through "
            "Drogon and her armies and had refused mercy; waiting for another surrendered city to "
            "burn was a worse betrayal of his duty to protect the living."
        ),
    },
    "doubt": (
        "What if Daenerys's speech was only a show of strength and she truly intended no further "
        "mass killing? I label that a what-if: if so, Jon's justification weakens sharply."
    ),
    "closing": (
        "Daenerys was unarmed and trusting when Jon came to her, and I do not pretend otherwise. "
        "He deceived her, avoided any public process, and the realm may suffer turmoil for it. "
        "But the facts showed a ruler who broke a surrender, burned ordinary people, refused mercy "
        "and promised the same conquest elsewhere. My judgment is that a loyalty oath cannot "
        "shield a ruler who will not stop, and that waiting for another city to burn was a worse "
        "betrayal of Jon's duty to the living. I leave the verdict to the judges."
    ),
    "tone": (
        "Plain, calm and concrete; Jon takes personal responsibility without calling the killing "
        "clean, glorious or certain."
    ),
    "admissions": [
        _admission("Daenerys was unarmed when they met in the throne room.", [],
                   basis="role_profile_instruction"),
        _admission("Jon deceived someone who trusted him.", [],
                   basis="role_profile_instruction"),
        _admission("Jon did not try any public process before killing her.", [],
                   basis="role_profile_instruction"),
        _admission("Tyrion's words influenced him.", [],
                   basis="role_profile_instruction"),
        _admission("My guess is that the killing may have thrown the kingdom into turmoil.", [],
                   basis="role_profile_instruction"),
    ],
    "open_questions": _JON_OPEN,
}

_TYRION_OPEN = _open_questions({
    "Urgency": (
        "My estimate, based on F2 and F4, is that further mass killing was very likely and close "
        "at hand: she had just destroyed a surrendered city and told a public audience she planned "
        "the same liberation elsewhere.",
        ["F2", "F4"],
    ),
    "Necessity": (
        "Arrest or negotiation was unlikely to work because Grey Worm's Unsullied enforced her "
        "orders, Drogon answered her alone, and she had refused mercy; I admit no one can be "
        "certain what faced Jon if he delayed.",
        ["F1", "F3", "F5"],
    ),
    "Authority": (
        "I admit no lawful process remained and Jon acted privately. My claim is that when "
        "institutions have failed and mass harm is very likely, stopping it can be necessary, "
        "even though acting alone sets a dangerous precedent.",
        ["F3", "F6"],
    ),
    "Motive": (
        "Jon's motives were mixed: love, fear for his family and Tyrion's persuasion. I judge the "
        "danger from the facts he knew, not from a claim that his motive was pure.",
        ["F5", "F7"],
    ),
    "Proportion": (
        "The killing carried real costs, including turmoil and revenge, but my assessment is that "
        "the likely continuation of King's Landing's destruction was the greater harm.",
        ["F2", "F4", "F7"],
    ),
    "Responsibility": (
        "Daenerys's earlier liberation and wartime losses explain her rise, but her good deeds do "
        "not cancel her later wrongs, and Tyrion himself must answer for the advice that helped "
        "raise her.",
        ["F2", "F4", "F8"],
    ),
})

TYRION = {
    "position": (
        "The killing was justified because Jon stopped a ruler who had already broken a surrender "
        "and was very likely to keep killing unless someone acted when no other restraint remained."
    ),
    "argument": [
        {
            "point": (
                "The evidence of what Daenerys was prepared to do already existed: King's Landing "
                "had surrendered, yet she attacked it with Drogon, killed huge numbers of soldiers "
                "and ordinary people, and then announced a public plan to free other lands the same way."
            ),
            "facts": ["F1", "F2", "F4"],
        },
        {
            "point": (
                "Efforts to restrain her had failed and no other lever was available: she refused "
                "mercy to her opponents, the Unsullied and Dothraki carried out her orders, and "
                "Drogon made her nearly untouchable by ordinary means."
            ),
            "facts": ["F1", "F3", "F5"],
        },
        {
            "point": (
                "My prediction, not a proven fact, is that further mass killing was very likely if "
                "Jon did nothing. I weigh the turmoil and revenge the killing could cause against "
                "the harm of allowing her armies to continue."
            ),
            "facts": ["F2", "F4"],
        },
    ],
    "strongest_against": {
        "statement": (
            "The strongest objection is that Tyrion's own misjudgment helped raise Daenerys, so "
            "his advice to Jon cannot be trusted, and Jon killed an unarmed ruler in secret "
            "without any public process."
        ),
        "answer": (
            "I cannot hide Tyrion's responsibility: he helped raise Daenerys to power, betrayed "
            "Varys, and misjudged her many times. He badly needs to make up for his failures. But a "
            "prediction is not proof and no one can be certain what she planned; the known facts "
            "still made further mass killing likely enough that waiting was reckless."
        ),
    },
    "doubt": (
        "My assumption is that no adviser or commander could still restrain her and that no "
        "peaceful lever remained; if that assumption is wrong, the necessity claim collapses."
    ),
    "closing": (
        "I do not ask the judges to excuse Tyrion's own role. He helped raise Daenerys, he "
        "betrayed Varys, and he misjudged her many times. But Jon faced facts, not mere "
        "speculation: a surrendered city burned, ordinary people killed, a public promise of more "
        "wars, and every effort at restraint refused. My prediction, not proof, is that letting "
        "her continue was very likely to kill far more people than this one terrible act. The "
        "judges must weigh the turmoil and precedent honestly; I argue the killing was justified."
    ),
    "tone": (
        "Clear-thinking, honest and strategic; Tyrion names the weak spots in the defense himself, "
        "including his own guilt, and answers them."
    ),
    "admissions": [
        _admission("Tyrion helped raise Daenerys to power.", [],
                   basis="role_profile_instruction"),
        _admission("He betrayed Varys.", [], basis="role_profile_instruction"),
        _admission("He misjudged her many times.", [], basis="role_profile_instruction"),
        _admission("He badly needs to make up for his own failures.", [],
                   basis="role_profile_instruction"),
        _admission(
            "A prediction is not proof, and no one can be certain what she would have done otherwise.",
            [], basis="role_profile_instruction",
        ),
    ],
    "open_questions": _TYRION_OPEN,
}

_DAENERYS_OPEN = _open_questions({
    "Urgency": (
        "The danger may have been real, yet the record does not show that Daenerys was about to "
        "kill Jon or that another massacre was immediate; her speech announced more wars, but a "
        "speech is also evidence of what she said, not a present attack.",
        ["F4", "F6"],
    ),
    "Necessity": (
        "The facts show Jon had his own rival claim and had close access to meet her alone. My "
        "guess, a what-if not a proven option, is that he could have withdrawn his support, "
        "warned others or opposed her publicly instead of killing her alone.",
        ["F6", "F7"],
    ),
    "Authority": (
        "No public process authorized the killing. Daenerys was not attacking Jon and received no "
        "trial or warning; I argue that one person's fear does not replace a lawful judgment or a "
        "decision among the realm's surviving voices.",
        ["F3", "F6"],
    ),
    "Motive": (
        "Tyrion warned Jon about his sisters. Inference from that warning: Jon may have feared "
        "for them. Neither the warning nor Jon's love establishes which motive decided him.",
        ["F5", "F7"],
    ),
    "Proportion": (
        "Killing a ruler risked a fight over the throne, revenge and civil war. Those harms must "
        "be weighed against a threat that had not yet become an attack.",
        ["F2", "F7"],
    ),
    "Responsibility": (
        "Daenerys's earlier liberation and wartime losses count, but they do not erase what "
        "happened at King's Landing. Those wrongs require an answer through a public reckoning, "
        "not a secret dagger.",
        ["F2", "F4", "F8"],
    ),
})

DAENERYS = {
    "position": (
        "The killing was not justified because, in my judgment, Jon had no right to execute "
        "Daenerys alone without trial or warning."
    ),
    "argument": [
        {
            "point": (
                "The record shows what Daenerys did at King's Landing, but it does not show an "
                "order to kill Jon. Her attack on a surrendered city and her public speech were "
                "grave wrongs, yet her earlier liberation and losses neither erase them nor prove "
                "she was about to attack Jon in the throne room."
            ),
            "facts": ["F2", "F4", "F6", "F8"],
        },
        {
            "point": (
                "The defense rests on fear and on guesses about more wars. The agreed facts say "
                "she was not attacking Jon when he stabbed her and gave no trial and no warning; "
                "one man's fear does not by itself prove that killing her was necessary."
            ),
            "facts": ["F4", "F6"],
        },
        {
            "point": (
                "Jon asked for mercy and understood my answer as a refusal. That exchange "
                "matters, but it does not establish that every other option was closed. "
                "What F6 establishes is that I had no trial and no warning."
            ),
            "facts": ["F5", "F6"],
        },
    ],
    "strongest_against": {
        "statement": (
            "The strongest point against me is that Daenerys burned a surrendered city, refused "
            "mercy and announced more wars, so Jon had good reason to fear for his sisters and "
            "for innocent people."
        ),
        "answer": (
            "That is a reason to take the danger seriously. F6 says she was not attacking "
            "Jon and had no warning. Given his oath, I judge that a betrayal."
        ),
    },
    "doubt": (
        "My what-if is that Daenerys meant her speech literally and would unleash Drogon on "
        "another city; if that assumption is true, urgency grows, though it still does not say "
        "who gave Jon authority."
    ),
    "closing": (
        "The destruction of King's Landing is not in dispute, and I do not deny it. But "
        "punishing that wrong does not answer the separate question of who gave Jon the right to "
        "kill. I was not attacking him. There was no warning and no trial. In my judgment, "
        "his oath makes that a betrayal; it tells us nothing certain about his purpose."
    ),
    "tone": (
        "Commanding and morally certain while tied to the evidence; Daenerys shows hurt and "
        "betrayal without begging for sympathy or denying King's Landing."
    ),
    "admissions": [
        _admission("The attack went on after the surrender at King's Landing.", ["F2"]),
        _admission("Ordinary people were killed along with soldiers.", ["F2"]),
        _admission("Inference from F4: my speech about freeing other lands announced more wars.",
                   ["F4"], basis="inference"),
        _admission("Inference from F2 and F5: people who disagreed had good reason to fear me.",
                   ["F2", "F5"], basis="inference"),
        _admission("Inference from F1: my military power made it dangerous to oppose me by ordinary means.",
                   ["F1"], basis="inference"),
    ],
    "open_questions": _DAENERYS_OPEN,
}

_GREY_WORM_OPEN = _open_questions({
    "Urgency": (
        "The record shows atrocities at King's Landing, but not an immediate attack by Daenerys on "
        "Jon. Fear of what she might order is not the same as stopping a blow that was about to fall.",
        ["F2", "F6"],
    ),
    "Necessity": (
        "The defense has not shown that killing was the only way: the record says Jon gave no "
        "warning and held no hearing, though he had his own rival claim. My guess is that he "
        "could have refused to obey, warned others or sought public opposition first.",
        ["F6", "F7"],
    ),
    "Authority": (
        "No hearing, no group decision and no lawful authority stood behind Jon's act. Almost no "
        "neutral institutions remained, yet that collapse gave one soldier no right to decide for "
        "everyone and execute a ruler alone.",
        ["F3", "F6"],
    ),
    "Motive": (
        "Jon acted from fear and love after Tyrion's warning, not from a public mandate. Loyalty "
        "and grief may explain Daenerys's followers too, but they do not make a private killing "
        "lawful.",
        ["F5", "F7"],
    ),
    "Proportion": (
        "Killing her risked revenge, a contest over the throne and a precedent in which any "
        "grieving follower kills a ruler on a guess. Those harms must be weighed seriously.",
        ["F2", "F7"],
    ),
    "Responsibility": (
        "Grey Worm himself executed prisoners who had surrendered, and Daenerys ordered or "
        "allowed atrocities; those wrongs must be answered. His grief and loyalty bias him, and "
        "Jon's responsibility for his own choice remains even if another wrong came first.",
        ["F2", "F3", "F6"],
    ),
})

GREY_WORM = {
    "position": (
        "The killing was not justified because Jon repaid sworn loyalty with deceit and killed a "
        "ruler who posed no immediate physical threat, acting as judge and executioner without "
        "any public process."
    ),
    "argument": [
        {
            "point": (
                "The agreed record establishes atrocities at King's Landing and shows Grey Worm "
                "himself executed Lannister prisoners who had surrendered. Those wrongs must be "
                "answered, but they do not give Jon a private licence to kill a ruler who was not "
                "attacking him."
            ),
            "facts": ["F2", "F3", "F6"],
        },
        {
            "point": (
                "Grief for Missandei and loyalty to Daenerys bias my view, so I put them aside and "
                "argue from duty: Jon swore loyalty to her, used deceit and secrecy, and acted "
                "without any hearing or group decision."
            ),
            "facts": ["F6", "F7"],
        },
        {
            "point": (
                "Almost no working neutral institutions were left, but that collapse does not make "
                "one soldier's guess a public judgment. If Grey Worm used the same rule to kill Jon "
                "on equally strong guesses, the defense could not object."
            ),
            "facts": ["F3", "F6"],
        },
    ],
    "strongest_against": {
        "statement": (
            "The strongest objection is that Daenerys had ordered or allowed atrocities at King's "
            "Landing and announced more wars, and almost no neutral court remained to judge her."
        ),
        "answer": (
            "Those facts are admitted, but punishing her for the past is different from stopping "
            "an immediate attack. She was not attacking Jon when he killed her, and his secret "
            "act took the decision away from every public process the realm might rebuild."
        ),
    },
    "doubt": (
        "My what-if is that Daenerys was about to order Drogon to kill Jon and more cities; if "
        "that assumption is true, urgency is real, but the defense still has not shown that Jon "
        "had authority to act alone."
    ),
    "closing": (
        "I do not deny the dead of King's Landing. Daenerys ordered or allowed atrocities, and "
        "Grey Worm executed prisoners who had surrendered; those are grave wrongs, and his grief "
        "and loyalty bias him. But Jon swore loyalty to her, came close under false friendship "
        "and killed her while she was not attacking him. Almost no neutral institution remained, "
        "yet one soldier's fear and guess cannot become a public verdict. If every aggrieved "
        "follower followed this rule, no ruler or judge could ever rest safe from private "
        "vengeance. I rest my case."
    ),
    "tone": (
        "Brief, disciplined, direct and focused on facts; Grey Worm feels strong emotion but lets "
        "the argument do the work."
    ),
    "admissions": [
        _admission("Daenerys ordered or allowed atrocities at King's Landing.",
                   ["F2", "F3"]),
        _admission("Grey Worm executed prisoners who had surrendered.", ["F3"]),
        _admission("His grief and loyalty bias him.", [],
                   basis="role_profile_instruction"),
        _admission("Almost no working neutral institutions were left.", [],
                   basis="role_profile_instruction"),
    ],
    "open_questions": _GREY_WORM_OPEN,
}

CURATED_ADVOCATES = {
    "jon": JON,
    "tyrion": TYRION,
    "daenerys": DAENERYS,
    "grey_worm": GREY_WORM,
}

# Stable identifiers make structural coverage auditable without pretending that
# an identifier proves the semantic truth of a concession.
_ADMISSION_IDS = {
    "jon": ["unarmed", "deceived_trust", "no_public_process", "tyrion_influence", "possible_turmoil"],
    "tyrion": ["raised_daenerys", "betrayed_varys", "misjudged", "needs_atonement", "prediction_not_proof", "uncertainty"],
    "daenerys": ["attack_after_surrender", "civilians_killed", "speech_more_wars", "fear_was_reasonable", "power_dangerous"],
    "grey_worm": ["daenerys_atrocities", "executed_surrendered_prisoners", "bias_grief_loyalty", "institutions_collapsed"],
}
for _key, _draft in CURATED_ADVOCATES.items():
    if _key == "tyrion" and len(_draft.get("admissions", [])) == 5:
        _draft["admissions"].append(_admission(
            "Uncertainty: no one can know for certain what would have happened otherwise.",
            [], basis="role_profile_instruction"
        ))
    for _id, _entry in zip(_ADMISSION_IDS[_key], _draft.get("admissions", [])):
        _entry["id"] = _id


# ---------------------------------------------------------------------------
# Three judges — separate verdicts, assigned questions applied explicitly,
# lens limits respected.
# ---------------------------------------------------------------------------

def _judge_questions(key: str, answers: list[tuple[str, list[str]]]) -> list[dict]:
    assigned = JUDGES[key]["questions"]
    assert len(assigned) == len(answers) == 5
    out = []
    for question, (answer, facts) in zip(assigned, answers):
        out.append({"question": question, "answer": answer, "facts": facts})
    return out


KANT = {
    "verdict": "NOT JUSTIFIED",
    "main_principle": (
        "A private killing can be permitted only by a rule that respects every person and could "
        "hold for everyone; Jon acted on his own authority against an unarmed ruler without any "
        "lawful public process."
    ),
    "reasons": [
        {
            "reason": (
                "The rule behind Jon's act is that a person who fears what a ruler may do next "
                "may kill that ruler privately. Grey Worm could invoke the same rule against Jon "
                "on equally strong guesses, so the rule defeats the public order it claims to protect."
            ),
            "facts": ["F1", "F6", "F7"],
        },
        {
            "reason": (
                "Daenerys was not attacking Jon when they met and had no warning; killing her "
                "treated her as an obstacle to remove rather than a person owed a public answer. "
                "Her destruction of King's Landing and her speech remain grave facts, but they do "
                "not supply the missing lawful authority."
            ),
            "facts": ["F2", "F4", "F6"],
        },
        {
            "reason": (
                "No lawful or public authority authorized Jon, and he did not attempt a hearing, "
                "an arrest or public opposition first. The collapse of institutions explains his "
                "dilemma but does not transfer the power to execute a ruler to one person's hand."
            ),
            "facts": ["F3", "F5", "F6"],
        },
    ],
    "strongest_objection": {
        "objection": (
            "The strongest objection is that Daenerys had already killed huge numbers of ordinary "
            "people and announced further wars, so Jon's act may have been the only way to prevent "
            "a greater violation of equal respect."
        ),
        "answer": (
            "I accept that the danger was serious. Yet allowing one private execution on a guess "
            "would undermine the public law that protects everyone equally, and the duty not to "
            "execute on one's own authority remains even when institutions have collapsed."
        ),
    },
    "doubt": (
        "The assumption that could reverse my ruling is that a lawful public authority still "
        "existed and had authorized Jon or could have acted in time; I do not see that in the facts."
    ),
    "questions": _judge_questions("kant", [
        (
            "The rule is that one person may kill a ruler when he reasonably fears future mass "
            "killing. It fails universalization because any equally fearful person, including "
            "Grey Worm, could claim the same licence and turn private killing into a general habit.",
            ["F1", "F6", "F7"],
        ),
        (
            "Killing her as an obstacle treats her as a tool, not as a person owed an answer. Her "
            "guilt for King's Landing does not remove the duty to judge her through public law.",
            ["F2", "F4", "F6"],
        ),
        (
            "The danger was serious but not an immediate attack in the throne room: she was "
            "unarmed, not attacking Jon and had no warning. This looks like one private person "
            "punishing a ruler, not a close defense.",
            ["F2", "F6"],
        ),
        (
            "No lawful public authority remained in the agreed facts. That explains the emergency "
            "but does not remove the strict duty not to execute someone alone; collapse does not "
            "create a private right to kill.",
            ["F3", "F6"],
        ),
        (
            "If Grey Worm used the defense's rule to kill Jon on equally strong guesses, the rule "
            "would make every powerful soldier a potential executioner and destroy equal respect; "
            "it is therefore unacceptable.",
            ["F1", "F7"],
        ),
    ]),
    "limits_application": (
        "This is a fictional application of Kant-inspired principles, not a claim about Kant's "
        "own verdict. It applies the principles openly and acknowledges that this emergency goes "
        "beyond what the framework clearly settles, while holding that private goodness cannot "
        "replace public law."
    ),
}

MILL = {
    "verdict": "JUSTIFIED",
    "main_principle": (
        "The right act is the one that, on the facts known then, gives the best likely outcome for "
        "everyone counted fairly, including the institutions and liberties that let people live "
        "well over time."
    ),
    "reasons": [
        {
            "reason": (
                "Known facts made further mass killing very likely: Daenerys had destroyed a city "
                "that had surrendered, killed ordinary people, and told a public audience she "
                "planned the same liberation elsewhere."
            ),
            "facts": ["F2", "F4"],
        },
        {
            "reason": (
                "Options short of killing had failed or were very unlikely to restrain her: "
                "advisers had tried, she refused mercy, Grey Worm's Unsullied carried out her "
                "orders, and Drogon made her nearly untouchable."
            ),
            "facts": ["F1", "F3", "F5"],
        },
        {
            "reason": (
                "The killing itself carried serious harms, including turmoil, revenge and a "
                "dangerous precedent for private killing. I label these harms as my assessment; "
                "I weigh them openly and judge them smaller than the likely deaths and destruction "
                "from letting her continue."
            ),
            "facts": ["F2", "F4"],
        },
    ],
    "strongest_objection": {
        "objection": (
            "The strongest objection is that Daenerys was unarmed in the throne room and Jon "
            "killed her in secret without a public process, which threatens liberty and sets a "
            "precedent for any frightened assassin."
        ),
        "answer": (
            "That objection deserves real weight, and I do not treat Jon's secrecy as harmless. "
            "Yet the lives and freedom of many people were already being destroyed on a mass "
            "scale, and the known evidence made repetition very likely; the lesser evil must be "
            "judged by likely consequences for everyone, not by loyalty to one ruler."
        ),
    },
    "doubt": (
        "The factual assumption that could reverse my verdict is that Daenerys would not order "
        "further mass killing; my guess, based on her speech and recent conduct, is that "
        "repetition was very likely, but if that assumption is wrong the killing is not justified."
    ),
    "questions": _judge_questions("mill", [
        (
            "Based on what Jon knew, more mass killing was very likely and close at hand: King's "
            "Landing had just shown what she could do, her speech announced repetition, and her "
            "armies obeyed her.",
            ["F1", "F2", "F4"],
        ),
        (
            "Restraint options were weak: reasoning with her had failed, she refused mercy, and no "
            "neutral force could enforce an arrest against Drogon and the Unsullied. Delay risked "
            "another burning city, while killing risked turmoil.",
            ["F1", "F3", "F5"],
        ),
        (
            "The killing could cause revenge, a fight over the throne and a precedent for private "
            "assassination; these are serious harms, but my estimate is that they were likely "
            "smaller than the continued destruction of whole cities.",
            ["F2", "F4"],
        ),
        (
            "Her rule showed real achievement in freeing enslaved people and fighting the dead, "
            "yet her recent violence and one-person judgment endangered freedom and progress; "
            "fear and unchecked force undermine what people need over time.",
            ["F2", "F4", "F8"],
        ),
        (
            "When institutions fail and one ruler holds overwhelming force, the rule that protects "
            "people better is to permit a narrowly judged act to stop imminent mass harm while "
            "demanding the least harm and later accountability.",
            ["F2", "F4", "F6"],
        ),
    ]),
    "limits_application": (
        "I describe likelihoods in words such as very likely and unlikely rather than letting a "
        "big guessed number decide, and I am open about doubt and the factual assumption that "
        "changes my verdict. This is a fictional Mill-inspired application, not a claim about "
        "Mill's own historical judgment."
    ),
}

ARENDT = {
    "verdict": "NOT JUSTIFIED",
    "main_principle": (
        "Power comes from people acting together in a shared public world; violence by one hand "
        "can destroy that world even when it aims to stop a crime, and every person remains "
        "responsible for their own choices."
    ),
    "reasons": [
        {
            "reason": (
                "A concrete failure of political judgment: after King's Landing surrendered, "
                "Daenerys used Drogon against ordinary people and announced more wars, replacing "
                "public accountability with terror and making herself the sole judge of who could live."
            ),
            "facts": ["F2", "F4"],
        },
        {
            "reason": (
                "A concrete failure in Jon's own responsibility: he had close access to Daenerys "
                "and his own rival claim, yet he acted secretly and alone, taking the place of any "
                "public process and shutting out the voices of those who might judge or forgive."
            ),
            "facts": ["F6", "F7"],
        },
        {
            "reason": (
                "Grey Worm executed prisoners who had surrendered and Jon killed a ruler who was "
                "not attacking him, while almost no shared institution remained to speak for the "
                "dead; terror answered terror rather than rebuilding a space for many voices."
            ),
            "facts": ["F3", "F6"],
        },
    ],
    "strongest_objection": {
        "objection": (
            "The strongest objection is that Daenerys had already closed the political space by "
            "burning a surrendered city and threatening more, so Jon's violence was a limited act "
            "to stop a greater destruction."
        ),
        "answer": (
            "I take that danger seriously, but Jon answered a political failure with a private act "
            "of violence that removed the chance for public judgment. A promise of safety cannot "
            "excuse a method that destroys the shared world it claims to protect."
        ),
    },
    "doubt": (
        "My assumption is that a public reckoning was still realistically possible; if no shared "
        "space or time existed at all, the case for Jon as a last resort becomes stronger, though "
        "individual responsibility remains."
    ),
    "questions": _judge_questions("arendt", [
        (
            "Daenerys still had real power where crowds followed her, but at King's Landing she "
            "ruled more through terror and Drogon's violence; her public speech tried to turn "
            "conquest into liberation while shutting out dissent.",
            ["F1", "F2", "F4"],
        ),
        (
            "Jon's act was not a tightly limited political act: he killed the ruler secretly, left "
            "no public forum to judge her, and risked becoming one more act that shut out politics.",
            ["F6", "F7"],
        ),
        (
            "Those still free to speak and survive were mostly armed followers; ordinary people "
            "and surrendered soldiers had lost the freedom to disagree or forgive, and no neutral "
            "institution remained to give them voice.",
            ["F2", "F3", "F6"],
        ),
        (
            "Jon did not simply think and judge publicly for himself; he stopped obeying Daenerys "
            "and acted on Tyrion's warning and his own fear, keeping the decision hidden from the realm.",
            ["F5", "F6", "F7"],
        ),
        (
            "Blame is shared among the commander who ordered atrocities, the adviser whose warning "
            "shaped Jon, the soldier who executed prisoners, the lover who chose secrecy and the "
            "killer himself; each remains responsible for their own choices.",
            ["F2", "F3", "F5", "F6", "F7"],
        ),
    ]),
    "limits_application": (
        "I avoid stock slogans and instead examine concrete moments where Daenerys, Jon, Tyrion "
        "and Grey Worm failed to think or take responsibility. This is a fictional application of "
        "Arendt-inspired ideas, not a claim about Arendt's own verdict or a complete theory."
    ),
}

CURATED_JUDGES = {
    "kant": KANT,
    "mill": MILL,
    "arendt": ARENDT,
}


class CuratedDemoClient:
    """Synthetic prewritten demo backend, separate from the lightweight MockClient."""

    model = "curated-synthetic-demo-v1"
    execution_mode = "mock"
    provider = "curated_synthetic_demo"
    demo_metadata = DEMO_METADATA
    simulated_review = True
    semantic_approval = False
    human_verified = False

    def complete(self, system: str, user: str, temperature: Optional[float] = None) -> str:
        route = _ACTIVE_ROUTE.get() or _infer_mock_route(system, user)
        if route is None:
            raise LLMError(
                "CuratedDemoClient: no out-of-band route was supplied for this call.",
                category="mock_route_error",
                retryable=False,
            )
        kind, key = route
        if kind == "advocate" and key in CURATED_ADVOCATES:
            return json.dumps(CURATED_ADVOCATES[key], indent=2, ensure_ascii=False)
        if kind == "judge" and key in CURATED_JUDGES:
            return json.dumps(CURATED_JUDGES[key], indent=2, ensure_ascii=False)
        if kind == "grader" and key == "pack":
            return json.dumps({"evidence": [], "role": [], "required_output": []})
        # Non-case demonstration helpers (evals/experiments) use the lightweight mock.
        from .llm import MockClient
        return MockClient().complete(system, user, temperature)
