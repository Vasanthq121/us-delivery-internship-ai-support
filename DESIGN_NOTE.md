# Design Note

## Failure modes

**1. Incorrect triage under ambiguous language.** A ticket may omit the product, impact, or exact error and contain words that map to multiple categories. I mitigate this with structured output, explicit category/urgency enums, retrieval evidence, confidence, and a deterministic local fallback. In production I would monitor low-confidence cases and disagreement between the model and rule-based checks, then sample them for review.

**2. Retrieval mismatch or stale knowledge.** A lexical retriever can surface a related document without finding the exact procedure, while a stale document can lead to a technically plausible but wrong response. I mitigate this by preserving document paths/headings as provenance, boosting exact error-code matches, and refusing to invent documents. Production monitoring should track retrieval hit rate and unanswered/low-confidence tickets; the KB should be versioned and re-indexed whenever documents change.

**3. Hallucinated or unsupported account-risk claims.** An account brief could overstate churn risk if it treats weak signals as facts. I separate account-level metadata from ticket-level evidence and require a direct ticket quote for ticket risk flags. The summary is generated only from the supplied account and last-90-day ticket data. Production quality gates should reject missing evidence and audit generated flags.

## Latency vs quality

The main quality-oriented choice is to retrieve multiple KB chunks before asking an LLM to classify a ticket. This adds a small retrieval cost but gives the model concrete product documentation and error-code context instead of relying only on its pretrained knowledge. If latency were the hard constraint, I would cache the chunk index, use exact error-code lookup before semantic retrieval, reduce the top-k context to 1–2 chunks, and use a smaller model for straightforward tickets while reserving the larger model for ambiguous cases.

## Data sensitivity

The supplied dataset is synthetic, but production tickets and account data may contain PII. The design minimizes exposure by using only the ticket text and the minimum retrieved KB context needed for classification. In a real deployment, I would add a PII-redaction step before any external model call, keep the KB local, encrypt data in transit and at rest, restrict logs from storing raw ticket bodies, and use an enterprise/private model endpoint with an explicit no-training/data-retention policy. API keys are loaded from environment variables and are never committed.

## Scaling

At 10× volume, the first bottlenecks are repeated KB retrieval, LLM calls, and synchronous API throughput. The current local lexical retriever is cheap but would eventually be replaced or supplemented by a persistent vector index with metadata filtering. I would batch asynchronous triage where possible, cache repeated error-code/document lookups, add request queues and rate limits, and record latency/error metrics. Account summaries can be parallelized by account because each account's 90-day ticket slice is independent. The evaluation harness should run in CI on every prompt/model change to catch regression before deployment.
