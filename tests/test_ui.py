"""Streamlit UI tests with a mocked assistant backend."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from streamlit.testing.v1 import AppTest

from core.models import AssistantResponse, Citation

APP_PATH = Path(__file__).resolve().parent.parent / "app" / "main.py"
REPO_ROOT = APP_PATH.parent.parent


class FakeAssistant:
    """Record questions and return predetermined structured responses."""

    def __init__(
        self,
        response: AssistantResponse | None = None,
        *,
        generates: bool = True,
    ) -> None:
        self.questions: list[str] = []
        self.generates = generates
        self.response = response or AssistantResponse(
            answer="Meals while traveling are reimbursed up to $100 per person per day.",
            status="ANSWERED",
            citations=(
                Citation(
                    source_id="POL-001:4",
                    citation="Expense and Travel Policy v4.0, §4 — Meals",
                    document_id="POL-001",
                    version="4.0",
                    section_number=4,
                    section_title="Meals",
                ),
            ),
            requires_human_review=False,
            escalation_department=None,
            limitations=(),
        )

    def ask(self, question: str) -> AssistantResponse:
        self.questions.append(question)
        return self.response

    def requires_generation(self, question: str) -> bool:
        return self.generates


def _app_text(app: AppTest) -> str:
    """Collect visible text from common Streamlit elements."""
    chunks: list[str] = []
    for collection in (
        app.markdown,
        app.text,
        app.caption,
        app.info,
        app.warning,
        app.error,
        app.success,
        app.title,
        app.header,
        app.subheader,
    ):
        for element in collection:
            value = getattr(element, "value", None)
            if value:
                chunks.append(str(value))
    for button in app.button:
        chunks.append(str(button.label))
    for expander in app.expander:
        chunks.append(str(expander.label))
    return "\n".join(chunks)


def _run_app(assistant: FakeAssistant | None = None) -> AppTest:
    """Start the app, optionally injecting a fake assistant."""
    app = AppTest.from_file(str(APP_PATH), default_timeout=15)
    if assistant is not None:
        app.session_state["assistant_override"] = assistant
    app.run()
    return app


def test_app_initializes_without_crashing() -> None:
    app = _run_app(FakeAssistant())
    assert not app.exception


def test_app_imports_core_when_launched_outside_repository_root(tmp_path: Path) -> None:
    """Streamlit Cloud runs app/main.py with app/ on sys.path and a foreign cwd."""
    launcher = tmp_path / "launch_app.py"
    launcher.write_text(
        "\n".join(
            [
                "import sys",
                "from pathlib import Path",
                f"APP_PATH = Path({str(APP_PATH)!r})",
                f"REPO_ROOT = Path({str(REPO_ROOT)!r})",
                "app_dir = APP_PATH.parent.resolve()",
                "repo_root = REPO_ROOT.resolve()",
                "cleaned = []",
                "for entry in sys.path:",
                "    if not entry:",
                "        continue",
                "    resolved = Path(entry).resolve()",
                "    if resolved in {repo_root, app_dir}:",
                "        continue",
                "    cleaned.append(entry)",
                "sys.path[:] = [str(app_dir), *cleaned]",
                "from streamlit.testing.v1 import AppTest",
                "app = AppTest.from_file(str(APP_PATH), default_timeout=15)",
                "app.run()",
                "assert not app.exception, app.exception",
                "import core.assistant",
                "assert Path(core.assistant.__file__).resolve().is_relative_to(repo_root)",
                "print('imported', core.assistant.__file__)",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    result = subprocess.run(
        [sys.executable, str(launcher)],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "imported" in result.stdout


def test_welcome_state_renders() -> None:
    app = _run_app(FakeAssistant())
    text = _app_text(app)

    assert "Meridian Assist" in text
    assert "Your guide to Meridian Hall Partners policies" in text
    assert "Prototype" in text
    assert "Welcome" in text
    assert "What is the current meal allowance?" in text
    assert "fictional-company demonstration" in text
    assert "not a production-approved enterprise AI system" in text
    assert "Do not enter real confidential, client, financial, or personal information" in text
    assert "configured external model provider" in text
    assert "may require human review" in text
    assert "never retained" not in text.lower()


def test_suggested_questions_use_the_assistant_path() -> None:
    assistant = FakeAssistant()
    app = _run_app(assistant)

    app.button(key="suggested_0").click().run()

    assert assistant.questions == ["What is the current meal allowance?"]
    assert app.session_state["messages"][0]["content"] == "What is the current meal allowance?"
    assert app.session_state["messages"][1]["role"] == "assistant"


def test_answered_responses_display_citations() -> None:
    assistant = FakeAssistant()
    app = _run_app(assistant)
    app.button(key="suggested_0").click().run()
    text = _app_text(app)

    assert "Policy guidance" in text
    assert "$100" in text
    assert "Policy sources" in text
    assert "Expense and Travel Policy v4.0, §4 — Meals" in text
    assert "ANSWERED" not in text


def test_clarification_responses_display_correctly() -> None:
    assistant = FakeAssistant(
        AssistantResponse(
            answer="Please enter a policy question so I can look up the relevant guidance.",
            status="NEEDS_CLARIFICATION",
            citations=(),
            requires_human_review=False,
            escalation_department=None,
            limitations=("The question was empty.",),
        )
    )
    app = _run_app(assistant)
    app.chat_input[0].set_value("Need help").run()
    text = _app_text(app)

    assert assistant.questions == ["Need help"]
    assert "More information needed" in text
    assert "Please add the missing details" in text
    assert "NEEDS_CLARIFICATION" not in text


def test_human_escalation_responses_display_correctly() -> None:
    assistant = FakeAssistant(
        AssistantResponse(
            answer=(
                "The supplied Expense and Travel Policy states that international per diem "
                "rates are published separately by Finance Operations."
            ),
            status="HUMAN_REVIEW_REQUIRED",
            citations=(
                Citation(
                    source_id="POL-001:2",
                    citation="Expense and Travel Policy v4.0, §2 — Pre-approval",
                    document_id="POL-001",
                    version="4.0",
                    section_number=2,
                    section_title="Pre-approval",
                ),
            ),
            requires_human_review=True,
            escalation_department="Finance Operations",
            limitations=("International per diem rates are referenced but not supplied.",),
        )
    )
    app = _run_app(assistant)
    app.chat_input[0].set_value("What is the international per diem rate?").run()
    text = _app_text(app)

    assert "Human review required" in text
    assert "Finance Operations" in text
    assert "This response is not an approval." in text
    assert "HUMAN_REVIEW_REQUIRED" not in text
    assert "Policy sources" in text


def test_missing_api_key_produces_safe_user_facing_message() -> None:
    assistant = FakeAssistant(
        AssistantResponse(
            answer=(
                "I could not produce a validated answer from the supplied policy evidence. "
                "Please contact the responsible department for help with this question."
            ),
            status="HUMAN_REVIEW_REQUIRED",
            citations=(),
            requires_human_review=True,
            escalation_department="Finance Operations",
            limitations=(
                "GEMINI_API_KEY is not configured. Set it in the environment or .env file.",
            ),
        )
    )
    app = _run_app(assistant)
    app.button(key="suggested_0").click().run()
    text = _app_text(app)

    assert "not fully configured" in text
    assert "Answer generation unavailable" in text
    assert "technical problem with answer generation" in text
    assert "Human review required" not in text
    assert "GEMINI_API_KEY" not in text
    assert "replace_with_your_api_key" not in text


def test_model_service_failure_is_not_presented_as_policy_review() -> None:
    assistant = FakeAssistant(
        AssistantResponse(
            answer=(
                "Answer generation is unavailable because the model service could not "
                "complete this request. Please try again later or contact the prototype "
                "administrator."
            ),
            status="HUMAN_REVIEW_REQUIRED",
            citations=(),
            requires_human_review=True,
            escalation_department=None,
            limitations=("The model service rejected the configured credentials.",),
        )
    )
    app = _run_app(assistant)
    app.button(key="suggested_1").click().run()
    text = _app_text(app)

    assert "Answer generation unavailable" in text
    assert "technical problem with answer generation" in text
    assert "Human review required" not in text
    assert "Technology Services" not in text
    assert "personal ChatGPT" not in text.lower()


def test_clear_chat_resets_conversation_state() -> None:
    assistant = FakeAssistant()
    app = _run_app(assistant)
    app.button(key="suggested_0").click().run()
    assert app.session_state["messages"]

    clear_buttons = [button for button in app.button if button.label == "Clear chat"]
    assert clear_buttons
    clear_buttons[0].click().run()

    assert app.session_state["messages"] == []
    assert "Welcome" in _app_text(app)


def test_overlong_question_is_rejected_without_calling_the_assistant(
    monkeypatch,
) -> None:
    monkeypatch.setenv("DEMO_MAX_QUESTION_CHARS", "20")
    assistant = FakeAssistant()
    app = _run_app(assistant)
    app.chat_input[0].set_value("This question is definitely too long").run()
    text = _app_text(app)

    assert assistant.questions == []
    assert "Please shorten your question" in text
    assert app.session_state["messages"] == []


def test_generation_limit_blocks_model_questions_with_a_friendly_message(
    monkeypatch,
) -> None:
    monkeypatch.setenv("DEMO_MAX_GENERATION_REQUESTS", "1")
    monkeypatch.setenv("DEMO_COOLDOWN_SECONDS", "0")
    assistant = FakeAssistant()
    app = _run_app(assistant)
    app.button(key="suggested_0").click().run()
    app.chat_input[0].set_value("What is the current mileage rate?").run()
    text = _app_text(app)

    assert assistant.questions == ["What is the current meal allowance?"]
    assert "reached its limit for generated answers" in text
    assert "Traceback" not in text


def test_deterministic_response_remains_available_after_generation_limit(
    monkeypatch,
) -> None:
    monkeypatch.setenv("DEMO_MAX_GENERATION_REQUESTS", "0")
    monkeypatch.setenv("DEMO_COOLDOWN_SECONDS", "0")
    assistant = FakeAssistant(
        AssistantResponse(
            answer="That question does not appear to be covered by the supplied Meridian Hall Partners policy documents.",
            status="NEEDS_CLARIFICATION",
            citations=(),
            requires_human_review=False,
            escalation_department=None,
            limitations=("The question is unrelated to the supplied policy documents.",),
        ),
        generates=False,
    )
    app = _run_app(assistant)
    app.chat_input[0].set_value("What is the weather in Boston today?").run()
    text = _app_text(app)

    assert assistant.questions == ["What is the weather in Boston today?"]
    assert "does not appear to be covered" in text
    assert "reached its limit for generated answers" not in text


def test_cooldown_blocks_a_second_generated_question(monkeypatch) -> None:
    monkeypatch.setenv("DEMO_MAX_GENERATION_REQUESTS", "20")
    monkeypatch.setenv("DEMO_COOLDOWN_SECONDS", "60")
    assistant = FakeAssistant()
    app = _run_app(assistant)
    app.button(key="suggested_0").click().run()
    app.chat_input[0].set_value("What is the current mileage rate?").run()
    text = _app_text(app)

    assert assistant.questions == ["What is the current meal allowance?"]
    assert "Please wait a few seconds" in text
