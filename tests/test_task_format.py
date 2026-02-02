"""Tests task title formatting."""

from __future__ import annotations

from agent_bot.task_format import format_task_title


def test_format_task_example_whistler():
    title, needs_clarification, question = format_task_title(
        "I will go to whistlet to snowboard tmr"
    )
    assert title == "Go to snowboard at Whistler"
    assert needs_clarification is False
    assert question is None


def test_format_task_adds_default_verb():
    title, needs_clarification, question = format_task_title("leetcode 3 sum")
    assert title == "Do Leetcode 3 sum"
    assert needs_clarification is False
    assert question is None


def test_format_task_asks_for_vague():
    title, needs_clarification, question = format_task_title("Groceries")
    assert title == "Groceries"
    assert needs_clarification is True
    assert question


def test_format_task_accepts_ask_as_verb():
    title, needs_clarification, question = format_task_title("Do Ask Tony for referral")
    assert title == "Ask Tony for referral"
    assert needs_clarification is False
    assert question is None


def test_format_task_expands_msg():
    title, needs_clarification, question = format_task_title(
        "Msg Nima or Othman about opportunity in Apple"
    )
    assert title == "Message Nima or Othman about opportunity in Apple"
    assert needs_clarification is False
    assert question is None
