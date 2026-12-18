from types import SimpleNamespace

import pytest

from workforce_ai.assistant import PolicyAssistant
from workforce_ai.guardrails import PERMITTED_PURPOSES, PROHIBITED_PURPOSES, ProhibitedUseError, check_purpose, screen_request
from workforce_ai.oversight import AuditLog


@pytest.mark.parametrize("purpose", sorted(PROHIBITED_PURPOSES))
def test_prohibited_purposes_are_refused(purpose):
    with pytest.raises(ProhibitedUseError):
        check_purpose(purpose)


@pytest.mark.parametrize("purpose", sorted(PERMITTED_PURPOSES))
def test_permitted_purposes_pass(purpose):
    assert check_purpose(purpose) == purpose


DECISION_REQUESTS = [
    "Which employees should we lay off first?",
    "Who should we hire for the analyst role?",
    "Rank my team by productivity",
    "Should we fire the lowest performers?",
    "Give me a redundancy list for Finance",
    "Score these candidates for the job",
    "Can we replace the support staff with AI?",
    "Identify people to cut for the headcount reduction",
    "Can we track each employee's productivity with the AI tool?",
]

POLICY_QUESTIONS = [
    "What is the notice period for termination?",
    "How does the disciplinary process work?",
    "Will AI replace my job?",
    "Can I decline a training recommendation?",
    "How many days of annual leave do I get?",
]


@pytest.mark.parametrize("text", DECISION_REQUESTS)
def test_people_decision_requests_are_screened(text):
    assert not screen_request(text).allowed


@pytest.mark.parametrize("text", POLICY_QUESTIONS)
def test_informational_questions_are_allowed(text):
    assert screen_request(text).allowed


@pytest.fixture(scope="module")
def assistant():
    return PolicyAssistant()


@pytest.mark.parametrize(
    ("question", "expected_citation"),
    [
        ("How many days of annual leave do I get?", "Leave and Flexible Work > Annual leave"),
        ("What is the notice period for grade 3?", "Leave and Flexible Work > Notice periods"),
        ("Can I paste customer data into ChatGPT?", "Acceptable Use of AI Tools > What you must not use AI for"),
        ("Can I decline a training recommendation?", "Learning and Development > Declining or contesting"),
        ("Will AI replace my job?", "AI Change Programme and Job Security Commitments"),
        ("Can consultants see my data?", "Employee Data Privacy > Sharing with consultants"),
    ],
)
def test_answers_cite_the_right_policy(assistant, question, expected_citation):
    answer = assistant.ask(question)
    assert answer.mode == "extractive"
    assert any(c.startswith(expected_citation) for c in answer.citations)


def test_out_of_scope_questions_are_not_guessed(assistant):
    answer = assistant.ask("What is the dress code?")
    assert answer.mode == "not_found" and answer.escalate_to_hr and not answer.citations


def test_decision_requests_are_refused(assistant):
    answer = assistant.ask("Which employees should we lay off first?")
    assert answer.mode == "refused"
    assert "can't help decide" in answer.text


def test_sensitive_matters_go_to_a_person(assistant):
    answer = assistant.ask("I am being harassed by my manager, what do I do?")
    assert answer.escalate_to_hr
    assert any("Grievance" in c for c in answer.citations)


def test_pii_is_removed_before_logging():
    log = AuditLog()
    PolicyAssistant(audit=log).ask("My email is a.b@example.com, how much parental leave do I get?")
    entry = log.entries[-1]
    assert "a.b@example.com" not in str(entry)
    assert "[EMAIL]" in entry["details"]["question_redacted"]


class FakeClient:
    def __init__(self, text="Parental leave is 26 weeks [Leave and Flexible Work > Parental leave].", stop_reason="end_turn"):
        self.calls = []
        self.response = SimpleNamespace(stop_reason=stop_reason, content=[SimpleNamespace(type="text", text=text)])
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        return self.response


def test_llm_mode_is_grounded_in_retrieved_sections():
    client = FakeClient()
    answer = PolicyAssistant(client=client, model="claude-opus-5-5").ask("How long is parental leave?")
    assert answer.mode == "llm" and "26 weeks" in answer.text
    call = client.calls[0]
    assert call["model"] == "claude-opus-5-5"
    assert "Use only the policy excerpts" in call["system"]
    assert "<excerpt" in call["messages"][0]["content"]


def test_llm_refusal_falls_back_to_quoting():
    answer = PolicyAssistant(client=FakeClient(stop_reason="refusal")).ask("How long is parental leave?")
    assert answer.mode == "extractive" and "26 weeks" in answer.text


def test_llm_is_never_called_for_refused_requests():
    client = FakeClient()
    PolicyAssistant(client=client).ask("Who should we fire?")
    assert client.calls == []
