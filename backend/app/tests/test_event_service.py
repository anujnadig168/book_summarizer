import pytest

from app.services.event_service import EventChecker, dance_proposals, unsupported_events

SUMMARIES = [
    "Darcy asks Elizabeth to dance, and she agrees. They talk about Wickham.",
    "Mr. Collins proposes to Elizabeth. She refuses him. Her mother is angry. Later he sits down. Then it rains. "
    "Charlotte is engaged to Mr. Collins.",
    "Jane thinks that both Darcy and Wickham were deceived. The old steward is dead.",
]


@pytest.mark.parametrize("claim, event", [
    ("Elizabeth has accepted Darcy’s proposal, but her mother disapproves.", "a marriage proposal"),
    ("Darcy asked for her hand.", "a marriage proposal"),
    ("Elizabeth refused Mr. Collins’s proposal.", ""),
    ("Charlotte is engaged to Mr. Collins.", ""),
    ("Jane is engaged to Wickham.", "an engagement"),
    ("Jane was engaged in conversation.", ""),
    ("Lydia died.", "a death"),
    ("Her mother feared that Jane died.", ""),
    ("Mrs. Bennet hoped that Jane would be married.", ""),
    ("The steward died.", ""),
    ("The wind shifts, then dies.", ""),
    ("Lydia eloped with Wickham.", "an elopement"),
    ("She learned that Wickham had a false story.", "a lie"),
])
def test_claims_about_big_events(claim, event):
    problem = EventChecker(*SUMMARIES).problem(claim)
    assert problem.startswith(event) if event else problem == ""


def test_finds_the_sentences():
    answer = "Elizabeth danced. Darcy proposed to Elizabeth.\nJane slept."
    assert list(unsupported_events(answer, EventChecker(*SUMMARIES))) == ["Darcy proposed to Elizabeth."]


def test_asking_for_a_hand_at_a_ball():
    ball = "The dancing began. Mr. Darcy surprised Elizabeth in his application for her hand, and she accepted him."
    assert dance_proposals("Darcy asks her hand; she accepts. They talk.", ball)
    assert dance_proposals("Elizabeth accepts Darcy’s proposal.", ball)
    assert not dance_proposals("Darcy asks Elizabeth to dance.", ball)


def test_real_proposal_is_kept():
    text = "Mr. Collins made his proposal of marriage to Elizabeth, and hoped for her hand."
    assert not dance_proposals("Mr. Collins asks for her hand.", text)
    assert not dance_proposals("Mr. Collins proposed to Elizabeth.", text + " They had danced the day before.")
