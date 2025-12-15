# SpaceX Agent Feature Roadmap

## Overview
This document outlines planned features for the SpaceX Conversational AI Agent beyond Phase 1.

---

## Phase 2: Reliability & Observability

### OpenTelemetry Tracing
- Distributed tracing across LLM calls, tools, and API requests
- Trace context propagation through async calls
- Integration with Jaeger/Zipkin for visualization

### Prometheus Metrics
- Query counts by type (simple/complex)
- Latency histograms (p50, p95, p99)
- Cache hit/miss rates
- Token usage per model
- Error rates by category

### Graceful Degradation
- Cached fallback responses when SpaceX API unavailable
- Stale-while-revalidate pattern for tool data
- User-friendly error messages

### Retry with Exponential Backoff
- Configurable retry policies per external service
- Jitter to prevent thundering herd
- Circuit breaker pattern for repeated failures

---

## Phase 3: Enhanced Capabilities

### Additional Tools
- `get_crew_info`: Astronaut details, mission assignments
- `get_starlink_status`: Satellite constellation data
- `get_company_info`: SpaceX company facts, milestones

### Query Rewriting
- LLM-based query clarification before tool invocation
- Expand abbreviations (F9 → Falcon 9)
- Resolve ambiguous references using conversation context

### Multi-tool Orchestration
- Query planner for complex multi-step questions
- Parallel tool execution where possible
- Result aggregation and synthesis

### Fact Verification
- Cross-check LLM statements against tool data
- Confidence scoring for responses
- Citation linking to source data

---

## Phase 4: User Experience

### Conversation Persistence
- SQLite for local storage
- Redis for distributed sessions
- Export/import conversation history

### User Preferences
- Preferred response format (concise/detailed)
- Favorite rockets/missions for quick access
- Notification preferences for upcoming launches

### Rich Formatting
- Markdown tables for comparisons
- ASCII timeline visualizations
- Launch countdown formatting

### Voice Interface
- Whisper API for speech-to-text
- Text-to-speech for responses
- Wake word detection

---

## Phase 5: Production Deployment

### REST API
- FastAPI endpoints: `/chat`, `/health`, `/metrics`
- OpenAPI documentation
- Request validation with Pydantic

### WebSocket Support
- Real-time streaming responses
- Connection management
- Heartbeat/reconnection logic

### Authentication & Security
- API key authentication
- Rate limiting per user/key
- Input sanitization

### Container Deployment
- Dockerfile with multi-stage build
- Kubernetes manifests
- Helm chart for configuration
- Health checks and readiness probes

---

## Implementation Priority

| Phase | Priority | Complexity | Business Value |
|-------|----------|------------|----------------|
| Phase 1 | High | Medium | High (cost reduction) |
| Phase 2 | High | Medium | High (reliability) |
| Phase 3 | Medium | High | Medium (features) |
| Phase 4 | Medium | Medium | Medium (UX) |
| Phase 5 | High | Medium | High (deployment) |

---

## Notes
- Phase 1 has a dedicated workplan: `docs/workplans/WP-PHASE1.md`
- Each phase should have comprehensive tests before moving to next
- Consider feature flags for gradual rollout
