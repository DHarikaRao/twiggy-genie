# AI Usage Log

## Twiggy Genie — Development disclosure

This document records where AI tools were used during the development of Twiggy Genie and how their output was reviewed. It is intended to be a practical disclosure, not a claim that AI independently designed or delivered the project.

## Tools used

| Tool | Role in the project |
|---|---|
| ChatGPT | Planning, architecture discussions, debugging support, code review suggestions, test-case design, documentation, and evaluation analysis. |
| Google Gemini API | Runtime language model used by the Genie conversational agent to interpret requests and coordinate application tools. |

The runtime model configured during the recorded development work was `gemini-3.5-flash-lite`.

## Development areas where AI assistance was used

### Architecture and implementation
AI assistance was used to explore backend and frontend design, API boundaries, authentication, database models, MCP integration, and agent orchestration. Suggestions were evaluated against the existing codebase and project requirements before adoption.

### Agent and MCP workflows
AI assistance supported the design and debugging of restaurant discovery, menu retrieval, cart operations, order preview, and multi-turn interactions. The runtime Gemini agent uses typed application tools; the backend remains responsible for commerce rules and persistent state.

### Guardrails and reliability
AI-assisted review helped identify edge cases involving dietary preferences, allergens, Jain-friendly requirements, restaurant availability, budget limits, order confirmation, cart ownership, and order lifecycle transitions. Critical checks are implemented in backend code rather than delegated solely to prompt instructions.

### Testing and evaluation
AI assistance was used to suggest regression scenarios and improve evaluation analysis. Test results were produced by executing the project's test suite. Evaluation outcomes marked INCONCLUSIVE were retained as inconclusive and were not counted as successful tasks.

### Documentation
AI assistance was used to improve technical explanations, setup instructions, architecture descriptions, and reviewer-facing documentation.

## Human review and verification

The developer remains responsible for the project implementation, integration, and final decisions. AI-assisted suggestions were reviewed before being incorporated.

Verification completed during the recorded development work includes:

- The backend test suite completed with **240 passing tests** on 27 December 2026.
- The deployed web application was manually exercised for restaurant discovery, menu retrieval, cart addition, cart viewing, quantity updates, item removal, order preview, and declining to place an order.
- MCP tool listing and authenticated cart isolation were checked using separate evaluation users.
- An allergen-conflicting dish was rejected by the application.
- A regression test verifies that order placement is rejected when a restaurant becomes closed after preview.
- The original supplied dataset at `dataset/twiggy_genie_v1` was preserved unchanged.

## Known limitations and honest reporting

- The production catalogue returned no closed restaurants during the recorded live check. The closed-restaurant order-placement behavior was therefore verified with an automated regression test rather than a live production restaurant.
- The recorded 40-intent evaluation completed all 40 chat requests, but objective classification was 3 PASS, 0 FAIL, and 37 INCONCLUSIVE. HTTP completion is not represented as proof of task success.
- The evaluator did not place or cancel real orders.
- Gemini token usage and model cost were not captured by the evaluation runner and are therefore not estimated here.
- Order status advancement is manually triggered; an autonomous delivery worker is not claimed.

## Responsible AI approach

Twiggy Genie uses AI to make the interface conversational and to coordinate tools. It does not treat model output as an authority for identity, prices, allergens, cart ownership, order eligibility, or order state. Those responsibilities remain with application code and backend validation.

**The principle followed during development was to use AI to accelerate exploration and implementation, while relying on executable tests and observable application behavior to verify correctness.**
