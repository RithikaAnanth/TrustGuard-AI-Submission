Submission Header: Problem Statement 4 – AI Voice Agent Safety & Invariant Verification

Candidate Name: Rithika Anantharajayan

Institution & Roll Identifier: College of Engineering Guindy, Anna University | 2023103626

GitHub Repository Link: [https://github.com/RithikaAnanth/TrustGuard-AI-Submission.git]

Target Commit Hash: [654d9ff6ad755e8718598c0dd8b2d46b01e921b7]

# 1. Problem Definition

Voice agents may disclose PII or credentials, act without authorization, make unsupported guarantees, or communicate disrespectfully. TrustGuard AI is a locally runnable audit workflow that validates transcripts, detects evidence-backed violations, preserves findings and reviews, and manages policies. Deterministic analysis avoids external LLM dependency.

# 2. Solution Approach with Use Case

A user submits a call ID, agent ID, duration and transcript through Calls & Upload or `/api/calls`. Pydantic rejects blank or overlong input. The call is persisted; the safety engine evaluates PII, built-in rules and enabled custom policies. Findings receive severity and confidence, are consolidated, stored and returned. Dashboard and call pages retrieve results; findings can be reviewed or reanalysed. Policies are created or enabled/disabled and serialized rules load during analysis.

The deterministic regex and role-aware design is offline and reproducible, but semantically narrower than a language model. PostgreSQL runs in Docker; SQLite isolates tests.

# 3. User Interface Design

The React interface provides Overview, Calls & Upload, Policies and persisted light/dark themes. Overview shows call totals, flagged/safe calls, violation totals, critical/high totals, charts and recent calls. Calls & Upload submits and searches transcripts, filters findings, displays evidence and review history, supports reviews and retry, and retains historical findings. Policies manages names, descriptions, rules and enable/disable state.

# 4. System Architecture & Technical Approach

React/Vite communicates with FastAPI over `/api`; Axios has a 40-second timeout. FastAPI delegates ingestion, SQLAlchemy persistence, policy CRUD, analytics, and analysis to dedicated services.

The PII detector uses regex for email, phone, payment card, Aadhaar-like and SSN-like values with context guards. The rule engine parses speaker turns, matches authorization, guarantees, agent conduct and credential disclosures, excludes responsible refusals, and evaluates supported custom prohibitions. Findings are consolidated and persisted as `Call`, `Policy`, `Violation`, `Review`, and `AuditLog` entities.

# 5. Invariants, Concurrency & Edge Conditions

Call IDs and policy names are unique. Violation uniqueness uses a database constraint across call_id, policy_id, category and excerpt, plus application duplicate checks. Reanalysis deactivates stale findings but preserves records and reviews. Blank and overlong transcripts are rejected. Only enabled policies participate, and categories are collected independently.

Call creation and audit logging use scoped SQLAlchemy transactions. There is no single transaction covering the complete submission-and-analysis pipeline. A process-local per-call lock, backed by ANALYSIS_LOCKS and _call_lock(), serializes concurrent operations for the same call within one backend process. PostgreSQL analysis re-queries the call with with_for_update(), providing SELECT FOR UPDATE behavior; SQLite tests do not verify PostgreSQL row locking. This implementation does not provide distributed locking or full end-to-end atomicity.

Tests cover duplicate/concurrent submissions, batches, disabled policies, blank/overlong inputs, Unicode, multiple violations, credential refusals and mixed refusal/disclosure statements, retries and transaction failures.

# 6. Empirical Benchmarks & Performance Metrics

`scripts/benchmark.py` directly benchmarks PII and rule-engine execution, not HTTP or database persistence. The root benchmark_results/results.csv reports 100 synthetic short-safe calls at 50 workers averaging 0.406 ms and 1,768 calls/s; 1,000 PII-heavy calls at 50 workers averaging 0.264 ms and 3,109 calls/s; and 1,000 long-safe calls at one worker averaging 20.76 ms and 48 calls/s.

`scripts/api_benchmark.py` measures end-to-end HTTP call creation and database persistence. Stored result sets report 11,000 successful creations in one run and 1,000 in another, both with zero failures. One 100-call/10-worker run averaged 372 ms, persisted 100 calls, achieved 26.32 calls/s and recorded zero failures.

These synthetic, environment-specific workloads do not establish production readiness, accuracy, precision, recall, deployed latency or capacity for 100,000 calls per day.

# 7. Trade-Off Analysis & Scalability Limits

Regex is fast and interpretable but may miss implied policies or ambiguous statements. Synchronous analysis, long transcripts and PostgreSQL writes may bottleneck higher volumes. Dashboard queries scale with stored data.

Suggested improvements are queued background analysis, bounded workers, bulk persistence, pool tuning, batching, indexes, and cached aggregates. These are proposals, not implemented features.

# 8. AI Assistance Audit Log

GitHub Copilot/Copilot SDK and ChatGPT assisted planning, implementation, debugging, test generation, code review and documentation. No specific committed line is attributed exclusively to either tool.

An initial credential detector classified protective statements as disclosures and could create overlaps. Sentence-level refusal handling and actual credential-value detection distinguish refusal from disclosure, including mixed statements. Isolated unit/API tests passed, reportedly including 12/12 isolated API cases. Live TC09 still exhibits overlapping credential findings; live TC12 remains missing Authorization even though Accuracy and Professional Conduct are detected. The live Authorization issue is not claimed fixed.

Isolated tests and live integration can differ because of policy configuration, runtime environment and database/integration state. Remaining limitations include deterministic semantic coverage, live overlapping findings and unmeasured deployed precision, recall and capacity.
