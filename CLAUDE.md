# Project Context
Building a production conversational AI agent 

## Project Memory Protocol

This project uses MemoryGraph for team knowledge sharing.

### When to Store
- Solutions to project-specific problems
- Architecture decisions and rationale
- Deployment procedures and gotchas
- Performance optimizations
- Bug fixes and root causes

### Tagging Convention
Always include these tags:
- Project name: "my-app"
- Component: "auth", "api", "database", etc.
- Type: "fix", "feature", "optimization", etc.

### Example
When fixing a bug:
1. Store the problem (type: problem)
2. Store the solution (type: solution)
3. Link them: solution SOLVES problem
4. Tag both with component and "bug-fix"


## Development Process

### TDD: Red-Green-Refactor (Kent Beck)
1. **Red**: Write a failing test that defines expected behavior
2. **Green**: Write minimal code to make the test pass
3. **Refactor**: Clean up while keeping tests green

```
Test → Fail → Implement → Pass → Refactor → Repeat
```

Rules:
- Never write production code without a failing test
- Write only enough test to fail (compilation counts)
- Write only enough code to pass the failing test
- Tests are first-class code, keep them clean

### Tidy First (Kent Beck)
Before adding behavior, ask: "Should I tidy first?"

**Tidy = structural change (no behavior change)**
**Feature = behavior change**

Tidying moves (do these BEFORE feature work):
- Guard clauses (early returns over nested ifs)
- Dead code removal
- Extract helper/function
- Normalize symmetries (consistent patterns)
- Rename for clarity
- Reorder for reading

Workflow:
```
1. See messy code blocking your feature
2. STOP - don't mix tidying with feature
3. Tidy in separate small commits
4. Then implement feature in clean code
```

Commit pattern:
```
git commit -m "tidy: extract validation helper"
git commit -m "tidy: guard clause in process()"
git commit -m "feat: add booking confirmation flow"
```

## Subagent Routing
Use the appropriate subagent for specialized tasks:

| Task | Subagent | Trigger |
|------|----------|---------|
| System design, architecture | `architect` | "design", "architecture", "how should we structure" |
| Writing production code | `implement` | "implement", "create", "write code", "add" |
| LangGraph graphs/nodes | `langgraph` | "graph", "state", "node", "routing", "LangGraph" |
| Tests and evaluation | `evaluate` | "test", "evaluate", "accuracy", "safety" |

## Tech Stack
- Python 3.11+, FastAPI, Pydantic v2
- LangGraph for agent orchestration
- Redis for session state, PostgreSQL for persistence
- OpenTelemetry for tracing, Prometheus for metrics

## Key Patterns
- Async everywhere
- Retry with exponential backoff on external calls
- Structured logging with trace_id
- Model routing: gpt-4o-mini for classification, gpt-4o for generation

## File Structure
```
src/
├── agent/          # LangGraph definition
├── tools/          # Agent tools
├── models/         # LLM clients
├── api/            # FastAPI endpoints
└── observability/  # Logging, metrics, tracing
tests/
├── unit/
├── integration/
└── evaluation/
```

## Commands
- `pytest tests/unit` - Run unit tests
- `pytest tests/evaluation -m eval` - Run LLM evaluations
- `uvicorn src.api.app:app --reload` - Run API server