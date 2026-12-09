"""Unit tests for ConversationBuffer."""
import pytest

from runtime.conversation_buffer import ConversationBuffer


def test_buffer_initialization() -> None:
    buf = ConversationBuffer(max_turns=5, max_tokens=100)
    assert buf.max_turns == 5
    assert buf.max_tokens == 100
    assert len(buf.get_turns()) == 0
    assert buf.estimate_tokens() == 0


def test_buffer_invalid_limits() -> None:
    with pytest.raises(ValueError, match="max_turns"):
        ConversationBuffer(max_turns=0)
    with pytest.raises(ValueError, match="max_tokens"):
        ConversationBuffer(max_tokens=0)


def test_add_and_retrieve_turns() -> None:
    buf = ConversationBuffer(max_turns=10, max_tokens=1000)
    t1 = buf.add_turn("user", "Hello NAV")
    t2 = buf.add_turn("assistant", "Greetings")

    turns = buf.get_turns()
    assert len(turns) == 2
    assert turns[0] == t1
    assert turns[1] == t2
    assert buf.estimate_tokens() > 0


def test_sliding_window_turn_limit() -> None:
    buf = ConversationBuffer(max_turns=3, max_tokens=10000)
    for i in range(5):
        buf.add_turn("user", f"Message {i}")

    turns = buf.get_turns()
    assert len(turns) == 3
    assert turns[0].content == "Message 2"
    assert turns[1].content == "Message 3"
    assert turns[2].content == "Message 4"


def test_token_budget_pruning() -> None:
    buf = ConversationBuffer(max_turns=10, max_tokens=10)
    buf.add_turn("user", "short 1")
    buf.add_turn("assistant", "A" * 30)
    buf.add_turn("user", "A" * 30)

    turns = buf.get_turns()
    assert len(turns) < 3


def test_clear_buffer() -> None:
    buf = ConversationBuffer()
    buf.add_turn("user", "hello")
    buf.clear()
    assert len(buf.get_turns()) == 0
