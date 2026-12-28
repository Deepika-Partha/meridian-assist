# Meridian Assist
## Project Overview

**Project:** Meridian Assist  
**Organization:** Meridian Hall Partners (fictional)  
**Project Type:** AI-Powered Employee Policy Assistant  
**Status:** Prototype implemented; v0.7.0 live retest and independent human review recorded; Streamlit Community Cloud app deployed  
**Version:** 0.7.0

---

### 1. Executive Summary

Meridian Assist is a proposed AI-powered knowledge assistant designed to help employees at Meridian Hall Partners navigate internal company policies.

The system will provide accessible, evidence-grounded answers to routine questions about expenses, business travel, records management, communications, and acceptable AI usage.

Rather than replacing human judgment, Meridian Assist will serve as a first point of reference, helping employees locate relevant policy guidance while recognizing situations that require clarification or human intervention.

### 2. Problem Statement

Meridian Hall Partners' Operations team regularly responds to employee questions about internal policies.

A conversational policy assistant could reduce the effort required to locate routine guidance while improving the accessibility and consistency of policy information.

However, AI-generated answers introduce risks, including unsupported claims, outdated guidance, and inappropriate handling of sensitive information.

The solution must therefore prioritize accuracy, source traceability, and clear escalation boundaries.

### 3. Project Objectives

The primary objectives are to:

1. Provide employees with a conversational interface for policy questions.
2. Ground responses in supplied company policy documents.
3. Identify the relevant source document and section.
4. Distinguish applicable guidance from historical policy versions.
5. Acknowledge missing, ambiguous, or conflicting information.
6. Direct employees toward human review when appropriate.
7. Demonstrate a maintainable architecture suitable for future development.
8. Provide a documented and testable prototype accessible through a public URL.

### 4. Intended Users

**Primary users:** Meridian Hall Partners employees seeking internal policy guidance.

**Secondary users:** Operations personnel responsible for reviewing unresolved questions and maintaining policy documentation.

**Technical stakeholders:** Developers or administrators responsible for maintaining and extending the assistant.

### 5. Proposed Solution

Meridian Assist will use a retrieval-grounded language model workflow.

The system will retrieve relevant passages from approved policy materials, provide those passages as evidence to a language model, and generate a response with supporting citations.

When sufficient evidence is unavailable, the assistant will acknowledge the limitation rather than fabricate guidance.

### 6. Scope

**In scope**
- Conversational employee policy assistance.
- Retrieval from supplied fictional policy documents.
- Source attribution and version awareness.
- Missing-information and escalation handling.
- Testing and evaluation.
- Public prototype deployment.
- Technical documentation and Operations handoff.

**Out of scope**
- Processing real client or employee confidential information.
- Approving reimbursements or policy exceptions.
- Modifying company records.
- Accessing production enterprise systems.
- Replacing authorized Operations decisions.

### 7. Success Criteria

The prototype will be considered ready for handoff when:

- A reviewer can access and use the deployed assistant.
- The assistant answers supported questions using the supplied policies.
- Responses identify relevant source material.
- Missing or unsupported requests are handled appropriately.
- At least 10 distinct evaluation questions are documented.
- Testing includes unsupported questions and attempts to override instructions.
- The repository contains the required code, materials, test log, and handoff documentation.
- A walkthrough demonstrates the working solution and explains the engineering decisions.

### 8. Constraints and Assumptions

- The prototype will use fictional policy materials only.
- Free-tier services will be preferred.
- External AI services will not be treated as approved production systems.
- Policy version precedence will be verified against the supplied documents.
- Production deployment would require an additional security, governance, and approved-tool review.

### 9. Guiding Engineering Principles

**Accuracy before fluency:** A limited but supported answer is preferable to an unsupported confident response.

**Transparency:** Responses should be traceable to their sources.

**Maintainability:** Components should have clear responsibilities and minimal unnecessary dependencies.

**Human oversight:** The assistant should recognize when a question requires human judgment.

**Pragmatic simplicity:** Architectural complexity should be justified by measurable requirements.

### 10. Project Deliverables

1. Publicly accessible AI assistant.
2. GitHub repository containing source code and supporting materials.
3. Documented test results and improvement history.
4. Operations handoff documentation.
5. A 5–10 minute walkthrough video.

---

**Document status:** Updated to reflect the implemented v0.7.0 prototype and the deployed Streamlit Community Cloud demonstration. Historical planning language above is retained as the original project intent.  
**Next review:** After any later change to the deployed demonstration or evaluation record.
