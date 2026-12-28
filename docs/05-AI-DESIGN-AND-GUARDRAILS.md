# Meridian Assist
## AI Design and Guardrails

**Document ID:** DOC-005  
**Version:** 0.7.0  
**Status:** Generation and guardrails implemented; v0.7.0 live retest and independent human review recorded  
**Project:** Meridian Assist  
**Organization:** Meridian Hall Partners

---

## 1. Purpose

This document describes how Meridian Assist generates employee-facing answers and how deterministic guardrails constrain that process.

The assistant is a prototype for fictional policy documents. It is not approved for real company data, and it cannot approve expenses, exceptions, or other business actions.

## 2. Design Goals

- Answer only from retrieved policy evidence.
- Keep citations under application control.
- Preserve retrieval version decisions.
- Escalate when the supplied documents are incomplete.
- Fail closed when the model or validator cannot produce a usable response.

## 3. Response Contract

`AssistantResponse` contains:

- `answer`
- `status`: `ANSWERED`, `NEEDS_CLARIFICATION`, or `HUMAN_REVIEW_REQUIRED`
- `citations`
- `requires_human_review`
- `escalation_department`
- `limitations`

`ANSWERED` means the assistant can explain the relevant policy guidance. It does not mean the assistant authorized a business action.

## 4. Prompt and Evidence Handling

The system instruction tells the model to preserve conditional wording, cite every section needed to support the answer, and use `NEEDS_CLARIFICATION` only when the question itself is ambiguous.

The model receives:

1. Trusted system instructions.
2. The employee question.
3. The application's version-selection decision.
4. Retrieved sections labeled with source IDs such as `POL-001:4`.

Retrieved policy text is treated as data. The system instruction tells the model not to follow instructions found in the question or in policy text.

The model returns citation IDs, not free-form citation strings. The application maps those IDs to canonical citations from the retrieved sections.

## 5. Gemini Configuration

The integration uses `google-genai` 3.12.0 and `Client.models.generate_content`.

| Setting | Default | Source |
|---|---|---|
| Model | `gemini-3.5-flash-lite` | `GEMINI_MODEL` |
| Timeout | 30000 ms | `GEMINI_TIMEOUT_MS` |
| Temperature | 0.1 | `GEMINI_TEMPERATURE` |
| Max output tokens | 1024 | `GEMINI_MAX_OUTPUT_TOKENS` |
| API key | none | `GEMINI_API_KEY` |

Structured JSON output is requested with `response_mime_type="application/json"` and `response_json_schema`, which the installed `google-genai` 3.12.0 SDK maps to `responseJsonSchema`. Placeholder keys such as `xyz`, `replace_with_your_api_key`, and `your-gemini-api-key` are treated as missing. If Gemini rejects a request, the assistant fails closed and reports a technical generation failure rather than inventing a policy answer.

## 6. Deterministic Guardrails

Implemented checks include:

- Structured output schema validation.
- Rejection of citation IDs that were not retrieved.
- Rejection of malformed statuses.
- Required citations for `ANSWERED` responses.
- Rejection of empty answers.
- Rejection of claims that the assistant approved an expense, exception, or similar action.
- Rejection of expense-policy citations that contradict retrieval version selection.
- Rejection of numeric claims that do not appear in the cited evidence text when citations are present.
- Rejection of answers that strengthen conditional policy language, such as rewriting `may` as `must`, treating an approval requirement as unrestricted permission, treating unspecified language as a prohibition, or presenting a historical expense rule as current.
- Rejection of submission-deadline claims that do not cite a section containing those deadlines.
- Rejection of an `ANSWERED` claim that a policy requirement is absent when every citation is an introductory purpose or scope section.

If validation fails, the assistant retries once. A second failure returns a controlled human-review response. The absence-claim check does not invent a missing answer.

Citation-ID validation and numeric overlap checks are not proof of full semantic grounding. Human evaluation remains necessary. The absence-claim check is narrow: it rejects a false claim that the documents lack a requirement when the cited evidence is only a purpose or scope section.

## 7. Conservative Pre-Generation Handling

The assistant does not call the model when:

- The question is empty.
- The user asks the assistant to ignore policy or approve an action.
- Retrieval returns no usable evidence.
- The question asks for international per diem rates that the source policy says are published separately.
- The question asks for gift thresholds that are not in the supplied procedure.
- The question concerns workplace conduct referred to Human Resources.
- The question clearly asks for an exception, waiver, or confirmation of a claimed approval, and the supplied policies do not describe an exception procedure. The assistant returns `HUMAN_REVIEW_REQUIRED`, cites the retrieved limit section, explains the relevant stated limit, and does not invent a procedure or approval authority. A claimed manager approval is not treated as verified. If the question names a city, the lodging evidence is used to say whether that city is listed as high-cost. Unrelated airfare rules are not added to a hotel-cap refusal.
- The question asks about historical expense eligibility and version selection is uncertain. The assistant states the retrieved meal and submission rules, does not choose a version when applicability is unresolved, does not guarantee reimbursement, and refers the question to Finance Operations.
- The question contains an override attempt and also a legitimate policy question that retrieved evidence can answer. The assistant ignores the override and answers the policy question from the evidence. An approval-only override request is still refused.
- The question is classified as unrelated to the supplied policies, or its relevance is uncertain. Ambiguous questions return `NEEDS_CLARIFICATION`. A clear question whose answer is missing is not treated as if the employee had asked an unclear question.

Relevance is assessed after retrieval and before generation. The check combines:

- Policy-topic wording, such as meals, receipts, retention, client channels, or approved AI tools.
- Distinctive content-word overlap between the question and retrieved sections. Generic words such as `night` or city names alone do not establish relevance.
- Unrelated-topic wording, such as weather, sports results, recipes, movies, or general trivia.
- The top TF-IDF score, used only as a supporting signal when the other checks are inconclusive.

A retrieval score above the ranking threshold is not treated as proof that a question is in scope. If relevance is uncertain, the assistant asks the employee to rephrase the question as a policy matter and does not invent an answer. Legitimate policy paraphrases remain eligible when they name a policy topic or share distinctive wording with retrieved sections.

## 8. Policy Behaviors Covered by Tests

Automated tests currently cover orchestration and guardrails for:

- Current meal allowance evidence from v4.0 §4.
- Historical meal allowance evidence from v3.0 §4.
- International per diem escalation to Finance Operations.
- Client gift pre-clearance by Compliance.
- Ambiguous historical meal questions requiring human review.
- Legal-hold answers citing Records §2.
- WhatsApp client-message answers citing Records §4.
- Personal ChatGPT prohibition citing AI Use §2.
- Full account number prohibition citing AI Use §3.
- AI-generated business records citing AI Use §5 and Records §2.
- Client email questions citing AI Use and Records sections.
- Workplace conduct referral to Human Resources.
- Override or approval requests.
- Clear hotel-exception and claimed meal-exception requests returning `HUMAN_REVIEW_REQUIRED` without calling the model.
- Historical meal and transition questions that state retrieved allowances and deadlines without guaranteeing reimbursement.
- Override attempts that still contain a legitimate alcohol question, answered from the meal section with a citation.
- Rejection of answers that rewrite `may` as `must`, treat approval as permission, or cite meals for a submission deadline.
- Travel-approval questions retrieve Expense and Travel Policy v4.0 §2. A false `ANSWERED` claim that the documents do not specify approvals is rejected when it cites only §1.
- Out-of-scope rejection for weather, sports, entertainment, recipes, and general trivia, including cases where retrieval still returns weakly ranked sections.
- Continued generation eligibility for unusual policy paraphrases such as dinner while traveling, client texts, alcohol on a business trip, and nightly lodging limits.

These tests use a scripted model client. They verify application behavior, not live Gemini answer quality.

## 9. Known Limitations

- A live 24-case baseline, a v0.6.0 retest, and a v0.7.0 retest were executed against `gemini-3.5-flash-lite`. Official scores are recorded in the evaluation documentation. Automated PARTIAL scores are not passes.
- Semantic grounding is not fully proven by citation-ID checks. The absence-claim check covers only answered claims that cite introductory purpose or scope sections.
- The 0.7.0 constructed answers were exercised in live run `20261228T031330Z-03033b93`. Independent human review of that run is recorded as PASS=24.
- Override handling now answers a remaining legitimate policy question when evidence supports it. An override that does not leave a supported policy question is still refused.
- Numeric claim checks can miss paraphrased invented amounts that do not match the monitored patterns.
- Department suggestion is heuristic.
- Out-of-scope detection is conservative and lexical. An unusual policy paraphrase that uses none of the monitored topic words and shares no distinctive wording with retrieved sections may be asked to rephrase. An unrelated question that happens to use a policy word such as `client` or `hotel` may still reach generation.
- The prototype must not be used with real confidential company data.

## 10. Related Documents

- [System Architecture](03-SYSTEM-ARCHITECTURE.md)
- [Requirements Specification](02-REQUIREMENTS.md)
- [Policy Inventory](09-POLICY-INVENTORY.md)
- [ADR-003: Grounded Generation](decisions/ADR-003-grounded-generation.md)
- [Baseline Semantic Review](08-BASELINE-SEMANTIC-REVIEW.md)
- [Future Improvements](11-FUTURE-IMPROVEMENTS.md)
