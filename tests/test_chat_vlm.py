"""Unit tests for the OPQRST Chat VLM intake service."""

import pytest

from app.schemas import AgeGroup
from app.services.chat_vlm import ChatSessionState, ChatVLMService


@pytest.mark.asyncio
async def test_opqrst_three_turn_progression_and_handoff() -> None:
    vlm = ChatVLMService()
    state = ChatSessionState(session_id="vlm-1")

    msg1, done1, handoff1 = await vlm.process_turn(
        state, "I have a red itchy rash on my arm."
    )
    assert not done1
    assert handoff1 is None
    assert "scale of 1 to 10" in msg1.lower()

    msg2, done2, handoff2 = await vlm.process_turn(
        state, "Started 12 hours ago, pain is 3/10."
    )
    assert not done2
    assert handoff2 is None
    assert "allergies" in msg2.lower()

    msg3, done3, handoff3 = await vlm.process_turn(
        state, "Adult, allergic to penicillin, not pregnant."
    )
    assert done3
    assert handoff3 is not None
    assert handoff3.pain_scale == 3
    assert handoff3.duration_hours == 12.0
    assert handoff3.age_group == AgeGroup.ADULT
    assert "penicillin" in handoff3.allergies
    assert "triage" not in msg1.lower() or "LOW" not in msg1


@pytest.mark.asyncio
async def test_red_flag_triggers_immediate_handoff_on_turn_one() -> None:
    vlm = ChatVLMService()
    state = ChatSessionState(session_id="vlm-rf")

    _, done, handoff = await vlm.process_turn(
        state, "I have facial swelling and difficulty breathing after a sting."
    )
    assert done
    assert handoff is not None
    assert "facial swelling" in handoff.red_flag_symptoms_reported
    assert "difficulty breathing" in handoff.red_flag_symptoms_reported
