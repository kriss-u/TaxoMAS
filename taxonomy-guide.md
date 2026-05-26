# Bug Classification Taxonomy for Multi-Agent Systems

Each issue gets exactly one tag per category: root cause, manifestation, and
lifecycle stage plus substage.

---

## 1. Root Cause

The specific thing that was wrong. Every tag points to something you can locate
and fix. MAS-specific groups come first, followed by general software groups.

### Prompt & Model Interface

Bugs in how the system instructs the model or consumes its output.

| Tag                                | Definition                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| ---------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `prompt-missing-output-constraint` | The prompt does not specify the required output format, structure, or length, so the model produces something the caller cannot reliably parse                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              |
| `prompt-ambiguous-instruction`     | The prompt contains instructions that are imprecise or admit multiple valid interpretations, causing the model to follow a plausible but incorrect reading of the intended behavior. This includes cases where the instruction describes the correct outcome but fails to exclude incorrect approaches that a model may infer as equivalent, cases where the wording implies a relationship between concepts that does not reflect the actual invocation contract, and cases where a value embedded in the instruction was valid at authoring time but diverges from the runtime state the model operates in, causing the model to act on a stale or incorrect premise without any signal that the embedded value is wrong. |
| `wrong-model-for-task`             | The model assigned to a step lacks the capability (context length, instruction-following, domain knowledge) the step requires                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               |
| `model-output-not-normalized`      | A value produced by a model is used by a downstream system without a required normalization step being applied first. The normalization step may involve enforcing a canonical field name, stripping disallowed characters, applying a value constraint, quoting or escaping values to conform to a required format, or converting a value to a canonical form. Because the normalization step is absent, the downstream system that depends on those constraints rejects or misreads the value.                                                                                                                                                                                                                            |
| `model-output-not-validated`       | The model response or tool call arguments are checked against a constraint set that does not match the contract the model was given at invocation time. This includes any situation where the schema, type definitions, or validation rules used during output checking diverge from those used when the model was prompted, causing the system to reject outputs that correctly conform to what the model was told was valid.                                                                                                                                                                                                                                                                                              |

### Tool & Function Calling

Bugs in how tools are defined, registered, or interpreted.

| Tag                                 | Definition                                                                                                                                                                                                                                                                                                                                                                                                      |
| ----------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `tool-schema-wrong-type`            | A parameter or field in a tool's schema violates the structural or value contract expected by the receiving system, causing the tool definition to be rejected or misinterpreted at invocation time. This includes cases where a field holds a value outside the receiver's allowed set, a parameter has an incorrect type, or the schema structure does not conform to what the target API or runtime accepts. |
| `tool-schema-missing-parameter`     | A parameter the tool requires is absent from its schema, so the model never includes it in the call                                                                                                                                                                                                                                                                                                             |
| `tool-result-schema-undefined`      | The shape of the tool's return value is not defined or communicated, causing the model to misinterpret the result                                                                                                                                                                                                                                                                                               |
| `tool-schema-rejected-by-validator` | A tool schema is rejected by the validation layer because the validator applies rules or constraints that exceed the tool schema specification, preventing the tool from being invoked even though the schema correctly conforms to the contract under which it was defined.                                                                                                                                    |
| `tool-not-registered`               | A tool the agent needs is not registered in the context where it is called                                                                                                                                                                                                                                                                                                                                      |

### Agent Context & Memory

Bugs in how information is passed between agents or across steps.

| Tag                                | Definition                                                                                                                                                                                                                                                                                                                           |
| ---------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `context-truncated-before-handoff` | The context or memory passed to the next agent or step is cut short, causing loss of information needed to continue                                                                                                                                                                                                                  |
| `missing-termination-handler`      | A termination condition or callback is configured but never checked or invoked, causing the agent loop to continue past the intended stop point                                                                                                                                                                                      |
| `no-stop-condition-defined`        | An agent loop or agent step cycle has no defined termination criterion, causing it to run indefinitely or until an external timeout. Applies strictly to agent execution contexts. For general code loops, use `missing-exit-condition`.                                                                                             |
| `shallow-copy-when-deep-needed`    | Agent state is copied by reference when an independent copy was required, causing unintended shared mutation across agents. The bug is in the copy operation itself — the wrong copy strategy was used at the point of duplication.                                                                                                  |
| `stale-state-read`                 | A component reads a reference or resource that was valid at a prior point in execution but is no longer in a consumable or accessible state, causing the operation that depends on it to fail. The bug is in the read step: the reference was not verified for continued validity before use.                                        |
| `state-append-without-dedup`       | A shared accumulation structure receives a write operation at a point in the execution path that is reached more than once per logical unit of work, with no guard preventing the same logical entry from being added on each pass, causing the structure to grow beyond its intended size and contain logically duplicate records.. |
| `state-written-to-wrong-scope`     | An update is written to a local scope when it should go to a shared store, or vice versa, making it invisible to other agents                                                                                                                                                                                                        |

### Multi-Agent Coordination

Bugs in how agents are wired together, how they communicate, and how work is
handed off.

| Tag                                     | Definition                                                                                                                                                                                                                                                                                                                                                                                                          |
| --------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `undefined-inter-agent-message-schema`  | Two agents exchange messages with no agreed schema, causing one to produce output the other cannot parse                                                                                                                                                                                                                                                                                                            |
| `missing-propagation-to-internal-agent` | A field, capability, or input component present in a caller or outer configuration context is not forwarded to a delegated, nested, or sub-component invocation because the forwarding logic was either never implemented or was explicitly excluded under the assumption that an equivalent path existed, causing the inner component to operate without that value and fall back to a default or absent behavior. |
| `agent-output-not-emitted`              | A component produces a valid result value in memory but one or more fields of that result are never written into the payload forwarded to the next stage in the execution pipeline, causing the receiving component to operate without those fields and fall back to absent or default behavior. Does not apply when the result object itself was never constructed.                                                |
| `wrong-agent-routed-for-step`           | The orchestrator sends a task to an agent that does not have the right tools, context, or capability for it                                                                                                                                                                                                                                                                                                         |
| `shared-state-write-conflict`           | Two agents write to the same shared key concurrently without coordination, causing one to silently overwrite the other                                                                                                                                                                                                                                                                                              |
| `handoff-missing-required-context`      | When one agent transfers control or state to another agent, or when a prior session is restored for one or more agents, required context is omitted from the receiving agent's message history. This includes cases where filtering or selection logic during state transfer excludes messages that are necessary to maintain a valid, self-consistent conversational or execution context for the receiving agent. |
| `handoff-context-over-inclusion`        | The logic that selects or filters content for transfer to a receiving agent or model invocation includes entries that should be excluded, causing the receiver to operate on content that is invalid, irrelevant, or incompatible with its execution context, resulting in rejection or incorrect behavior.                                                                                                         |

### Retrieval & Knowledge

Bugs in how the system fetches or uses external knowledge.

| Tag                                | Definition                                                                                                                |
| ---------------------------------- | ------------------------------------------------------------------------------------------------------------------------- |
| `retrieval-query-too-vague`        | The query sent to the retrieval system is underspecified, returning irrelevant or overly broad results                    |
| `wrong-embedding-model-for-corpus` | The embedding model used at query time differs from the one used to index the corpus, making similarity scores unreliable |
| `retrieved-chunk-missing-context`  | The retrieved chunk is too small or starts mid-sentence, omitting surrounding context needed to interpret it              |

---

### Control Flow & Logic

Bugs where the sequence, branching, or termination logic of a step or workflow
is wrong.

| Tag                           | Definition                                                                                                                                                                                                                                                                                                                                                                                                         |
| ----------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `wrong-branch-condition`      | A conditional expression or routing decision uses an incorrect operator, variable, comparison, type-inappropriate truthiness evaluation, or an incomplete set of conditions, causing execution to follow the wrong path. This includes cases where a required branch for a valid input combination was never written, leaving that combination handled by a default or fallthrough path that does not apply to it. |
| `wrong-execution-order`       | Two or more operations or agent steps are sequenced incorrectly such that the correctness of the outcome depends on their order, including cases where a required operation is deferred to a later phase when it must occur inline, causing the earlier phase to complete in a state that diverges from what subsequent phases assume.                                                                             |
| `missing-exit-condition`      | A loop, recursive call, or iterative construct in general software code has no condition that causes it to stop, independent of any agent execution context. Does not cover agent loops or agent step cycles — use `no-stop-condition-defined` for those.                                                                                                                                                          |
| `unreachable-or-skipped-step` | A required step or handler is never reached because a condition above it always routes away from it                                                                                                                                                                                                                                                                                                                |

### Data & Type

Bugs where a value is stored, read, typed, or transformed incorrectly.

| Tag                             | Definition                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| ------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `wrong-index-or-key`            | A value is read from or written to the wrong location within a structured data source or object graph. This includes using an incorrect index, offset, map key, object property path, or source object, whether the path is too shallow, too deep, at the wrong key at any level of nesting, or resolved from the wrong containing object entirely, causing the system to silently resolve a missing, unrelated, or incorrectly scoped value instead of the intended one. |
| `null-or-uninitialized-access`  | A field, variable, or component state is read or used before a valid value has been assigned to it. This includes cases where an assignment was intended but never written, where a return value is silently discarded leaving a field at its zero or null value, and where a later read of that field proceeds as if valid state was present.                                                                                                                            |
| `type-mismatch`                 | A value is used with an access pattern or operation that does not apply to its runtime type, causing incorrect behavior or a runtime error. This includes cases where the value is of a valid but unaccounted-for type that the handling code was never written to support.                                                                                                                                                                                               |
| `incorrect-data-transformation` | A value or structured input is processed using logic that does not correctly apply to all valid forms that value may take, causing the logic to produce a result that omits, misrepresents, or invalidates entries whose form was not accounted for, while producing no error signal to the caller.                                                                                                                                                                       |

### Serialization & Schema

Bugs where data crosses a boundary and its format or shape does not match what
the receiver expects.

| Tag                             | Definition                                                                                                                                                                                                                                                                                                                   |
| ------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `serialization-format-mismatch` | Data is written in one format (e.g. JSON, Protobuf) but read expecting a different one                                                                                                                                                                                                                                       |
| `schema-field-mismatch`         | A data payload crossing a boundary between two components has a field whose name, type, value, nesting, or structural form does not conform to what the receiving side expects, including cases where a field value contains formatting artifacts introduced during construction that violate the receiver's value contract. |
| `missing-required-field`        | A field that the consuming code or model requires is absent from the payload                                                                                                                                                                                                                                                 |
| `encoding-error`                | A string or binary value uses the wrong character encoding or escaping                                                                                                                                                                                                                                                       |

### Validation & Configuration

Bugs where the system accepts bad input from a human or external service, or
starts with wrong settings. Does not cover model or tool output — use
`model-output-not-normalized` or `model-output-not-validated` for those.

| Tag                        | Definition                                                                                                                                                                                                                                                                |
| -------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `missing-input-validation` | A value from a human user or external non-LLM service is used without a presence, safety, or type check                                                                                                                                                                   |
| `overly-strict-validation` | A validation rule rejects input that is actually valid, causing false failures                                                                                                                                                                                            |
| `wrong-config-value`       | A required configuration asset or parameter holds a value, structure, or format that deviates from what the consuming system expects, causing the system to silently misread, skip, or reject the configuration and fall back to absent or incorrect behavior at runtime. |

| `missing-config-value`     | A required configuration entry is absent from a configuration asset, causing the consuming system to find no valid rule or parameter for the operation and fall back to a default or absent behavior that does not satisfy the operational contract. |

### API & Dependencies

Bugs where an external interface is called incorrectly or a dependency changed.

| Tag                                   | Definition                                                                                                                                                                                                                                                                                                                                                                                                |
| ------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `wrong-api-call`                      | A call to an external SDK, service, or internal interface uses the wrong method, accessor, or interface member to perform an operation, causing incorrect behavior, rejected requests, or unintended side effects. This includes cases where the correct interface was available but a version-specific or type-specific variant was used that does not apply to all valid inputs the system may receive. |
| `dependency-breaking-change`          | An upstream library, model, or service changed its interface or output in a way the code did not account for                                                                                                                                                                                                                                                                                              |
| `platform-or-version-incompatibility` | The code relies on the internal structure, behavior, or API of a runtime, library, or dependency version that differs from the version present in the execution environment, causing failures when multiple incompatible versions of the same dependency coexist or when a dependency version is upgraded without accounting for breaking internal changes.                                               |

### Concurrency

Bugs caused by timing or ordering issues between concurrent agents or threads.

| Tag                       | Definition                                                                                                                     |
| ------------------------- | ------------------------------------------------------------------------------------------------------------------------------ |
| `race-condition`          | Two concurrent agents or threads read and write shared state without coordination, producing order-dependent incorrect results |
| `missing-synchronization` | A shared resource is accessed without the required lock, mutex, or barrier                                                     |
| `async-ordering-error`    | Async operations resolve in a different order than assumed, causing a step to consume a value that is not yet ready            |
| `deadlock`                | Two or more agents or threads each hold a resource the other needs, blocking permanently                                       |

### Resources & Environment

Bugs where a finite resource is exhausted or the environment does not match what
the code expects.

| Tag                       | Definition                                                                                              |
| ------------------------- | ------------------------------------------------------------------------------------------------------- |
| `resource-not-released`   | A resource (memory, connection, file handle, thread) is acquired but never returned after use           |
| `resource-limit-exceeded` | A hard limit (memory, token budget, queue depth, rate limit) is hit and the code has no handling for it |
| `missing-env-dependency`  | The code requires a file, env variable, network endpoint, or service that is not present at runtime     |

### Missing Code

Bugs where required behavior was never written.

| Tag                     | Definition                                                                                                                                                                                                                                                                                                                                       |
| ----------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `unimplemented-path`    | A code path, handler, or agent step that must exist has not been written yet. Applies when the missing logic includes construction, transformation, or processing of a value, not merely its forwarding or emission.                                                                                                                             |
| `missing-error-handler` | A failure class exists for a specific operation, but no path to capture and forward that failure is defined or connected to the mechanism responsible for communicating outcomes to the caller or coordination layer, causing the system to either silently discard the failure or leave dependent completion structures permanently unresolved. |

---

## 2. Manifestation

How the bug presents itself when observing or testing a multi-agent system.

### Wrong or Missing Output

The system completes but its output is incorrect, absent, or unreliable.

| Tag                       | Definition                                                                                                                                                                                                                                                                                                                          |
| ------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `wrong-output`            | The system returns a response that is factually or structurally incorrect                                                                                                                                                                                                                                                           |
| `silent-failure`          | The system completes an operation without raising any error, signal, or observable exception, but the outcome diverges from the intended effect — including cases where the operation produces an actively harmful side effect such as data loss or corruption that is not surfaced to the caller or triggering agent.              |
| `inconsistent-output`     | Repeated runs with the same input produce meaningfully different results                                                                                                                                                                                                                                                            |
| `hallucinated-content`    | The model asserts facts, tool calls, or references that do not exist or were not grounded in any context                                                                                                                                                                                                                            |
| `partial-task-completion` | The system completes some steps but stops before finishing the full task, without surfacing an error                                                                                                                                                                                                                                |
| `bloated-output`          | The system produces a response or persisted artifact that is structurally correct and functionally valid but contains redundant, duplicate, or unnecessary data beyond what the consuming component requires, causing excess resource consumption in downstream steps without triggering an error or observable functional failure. |

### Crashes & Unhandled Errors

The system terminates or raises an error it does not recover from.

| Tag                   | Definition                                                                                                                                                                                                                                                    |
| --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `process-exit`        | The process terminates unexpectedly due to a panic, fatal signal, or unrecoverable runtime error — distinct from a caught or surfaced exception                                                                                                               |
| `unhandled-exception` | An exception is raised and propagates to the surface without being caught or translated into a meaningful response — covers crashes visible to the caller, not agent-internal failures such as a rejected model API payload caused by a bad message structure |
| `unrecovered-error`   | An error is raised and does not kill the process but is never caught or handled, leaving the system in a degraded or undefined state                                                                                                                          |
| `tool-call-error`     | A tool invocation returns an error that the agent does not handle, causing the step to fail                                                                                                                                                                   |

### Loops & Hangs

The system stops making progress or repeats itself without end.

| Tag                             | Definition                                                                                                                                                                                                                                                                                    |
| ------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `infinite-agent-loop`           | An agent repeatedly calls tools or itself in a cycle that never terminates                                                                                                                                                                                                                    |
| `hang`                          | The system stops responding entirely without raising an error or producing output                                                                                                                                                                                                             |
| `repeated-same-action`          | The agent keeps invoking the same tool or producing the same output on every iteration without making progress                                                                                                                                                                                |
| `ineffective-corrective-action` | A corrective mechanism executes and reports success on each invocation, but produces an outcome that does not satisfy the condition it was designed to resolve, causing the same corrective action to be triggered again on every subsequent invocation without converging on a stable state. |
| `deadlock`                      | Two or more agents or threads block each other permanently, preventing any further execution                                                                                                                                                                                                  |

### Timing & Performance

The system produces correct output but with unacceptable latency or resource
consumption.

| Tag                       | Definition                                                                                             |
| ------------------------- | ------------------------------------------------------------------------------------------------------ |
| `agent-timeout`           | An agent step or the entire run exceeds its time budget and is terminated                              |
| `performance-degradation` | The system runs significantly slower than expected given the workload                                  |
| `token-budget-exhausted`  | The conversation or context sent to the model exceeds its token limit, causing truncation or rejection |

### Multi-Agent Specific

Failures only observable when multiple agents are involved.

| Tag                           | Definition                                                                                                                        |
| ----------------------------- | --------------------------------------------------------------------------------------------------------------------------------- |
| `conflicting-agent-outputs`   | Two agents return contradictory results for the same question or task with no resolution                                          |
| `context-loss-across-handoff` | An agent receives a task but is missing context that a prior agent had, causing it to start from an incorrect or incomplete state |
| `wrong-agent-responded`       | A task is answered by an agent that was not the intended handler, producing an irrelevant or incorrect response                   |
| `premature-termination`       | The orchestrator or an agent decides the task is complete before it actually is, returning a partial result                       |

### State & Data Corruption

Internal state or data becomes invalid and the system does not detect it.

| Tag                     | Definition                                                                                                           |
| ----------------------- | -------------------------------------------------------------------------------------------------------------------- |
| `corrupted-agent-state` | The agent's internal state becomes inconsistent, causing it to behave incorrectly on subsequent steps                |
| `data-corruption`       | A value or artifact is modified incorrectly in transit or during processing, producing a structurally invalid output |
| `resource-leak`         | A resource (memory, connection, thread) is not released, causing gradual degradation over multiple runs              |

### Build, Setup & Tests

Failures that prevent the system from running at all.

| Tag                         | Definition                                                   |
| --------------------------- | ------------------------------------------------------------ |
| `import-or-install-failure` | A required module or package cannot be imported or installed |
| `build-or-ci-failure`       | The build or CI pipeline fails before the system runs        |
| `blocking-startup`          | The system fails to initialize and cannot accept any work    |
| `test-failure`              | One or more automated tests fail                             |

---

## 3. Lifecycle Stage and Substage

Where in the agent lifecycle does the bug occur? Pick one stage and one substage
that sits under it.

### `initialization`

Failures during setup, config loading, dependency wiring, or state restoration
before the agent starts doing work.

| Substage            | Definition                                                                                            |
| ------------------- | ----------------------------------------------------------------------------------------------------- |
| `config-or-params`  | Wrong config values, bad init parameters, or missing startup options                                  |
| `environment-setup` | Missing dependencies, env mismatches, or container/runtime setup issues                               |
| `state-restoration` | Prior thread, session, or agent state is not restored correctly on startup                            |
| `resource-loading`  | A prompt template, model weight, tool definition, or other required asset is missing or fails to load |

### `planning`

Failures while interpreting the user's goal, decomposing tasks, or selecting a
strategy before any tool is called.

| Substage              | Definition                                                                                           |
| --------------------- | ---------------------------------------------------------------------------------------------------- |
| `goal-interpretation` | Agent misreads the task or plans the wrong sequence of steps                                         |
| `input-validation`    | Structured input schema mismatch or missing validation before planning begins                        |
| `model-selection`     | The wrong LLM or model variant is chosen for a step — wrong capability, context length, or cost tier |
| `agent-routing`       | The orchestrator sends the task to the wrong sub-agent — wrong role, toolset, or scope               |
| `reasoning-gap`       | A required inference or intermediate reasoning step is missing or incorrect                          |

### `tool-invocation`

Failures when selecting, calling, or receiving results from a tool, plugin, or
external API.

| Substage                | Definition                                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| ----------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `tool-discovery`        | The required tool is missing, hidden, or not surfaced to the agent correctly                                                                                                                                                                                                                                                                                                                                                                                                              |
| `argument-construction` | Tool is called with wrong arguments, malformed payload, or incorrect call signature                                                                                                                                                                                                                                                                                                                                                                                                       |
| `authorization`         | Missing credentials, expired auth, or insufficient permissions block the tool call                                                                                                                                                                                                                                                                                                                                                                                                        |
| `result-parsing`        | The agent fails to correctly handle the outcome of a tool operation at the boundary between tool execution and the next model call. This includes failing to parse a tool response into the expected format, failing to reformat tool-specific fields from message history before passing to the model, and failing to catch or translate exceptions raised during tool execution before they propagate into the agent execution context with misleading or non-actionable error content. |

### `execution`

Failures during actual runtime of tasks: orchestration steps, background jobs,
or streamed operations.

| Substage                  | Definition                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              |
| ------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `concurrency-error`       | Two or more concurrent agents or threads interfere with each other through uncoordinated access to shared state                                                                                                                                                                                                                                                                                                                                                                                         |
| `async-timing-error`      | An async operation is consumed before it resolves, or operations complete in a different order than the code assumes                                                                                                                                                                                                                                                                                                                                                                                    |
| `streaming-failure`       | A step that involves a streamed response fails to produce the correct output because the stream lifecycle is not handled correctly. This covers any failure where the stream itself, the chunks it emits, or the logic that processes those chunks behaves differently than the consuming step expects, including but not limited to: interruption or truncation, out-of-order delivery, missing or suppressed chunk types, and processing logic that fires at the wrong point in the stream lifecycle. |
| `orchestration-error`     | A chained or nested workflow step executes in the wrong order, is skipped, or produces unexpected handoff behavior                                                                                                                                                                                                                                                                                                                                                                                      |
| `background-job`          | Task fails specifically when run asynchronously or detached from the foreground request                                                                                                                                                                                                                                                                                                                                                                                                                 |
| `output-integrity`        | Execution completes but returns corrupted, incomplete, or duplicated output                                                                                                                                                                                                                                                                                                                                                                                                                             |
| `response-postprocessing` | A failure occurs after a model or tool response is received but before the result is recorded or passed forward — for example, usage accounting, cost tracking, or metadata extraction                                                                                                                                                                                                                                                                                                                  |

### `multi-agent-coordination`

Failures in communication, delegation, or shared state across two or more
agents.

| Substage               | Definition                                                                           |
| ---------------------- | ------------------------------------------------------------------------------------ |
| `agent-graph-assembly` | The coordination framework or agent graph is wired incorrectly                       |
| `message-routing`      | A message is sent to the wrong agent, lost in transit, or delivered out of order     |
| `shared-context`       | Agents fail to share the correct state, memory, or working context with each other   |
| `handoff-policy`       | One agent ends or delegates work to another incorrectly, leaving work in a bad state |

### `output-validation`

Failures in checking, formatting, or annotating the final response before it is
delivered.

| Substage                   | Definition                                                                        |
| -------------------------- | --------------------------------------------------------------------------------- |
| `answer-correctness-check` | Output is not verified against requirements or constraints before delivery        |
| `data-fidelity`            | The final answer loses information, distorts data, or incorrectly mutates content |
| `citations-or-provenance`  | Citations, source links, or provenance metadata are missing, broken, or incorrect |
| `observability-gaps`       | Traces, logs, or metrics needed to diagnose the issue are absent                  |

### `feedback-and-recovery`

Failures in retrying, self-correcting, or recovering from a prior error during
the same session.

| Substage                  | Definition                                                                                                         |
| ------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| `retry-failure`           | A retry loop does not trigger when it should, triggers too many times, or retries without any change in approach   |
| `self-correction-failure` | The agent's reflection or correction pass produces a worse result, loops without converging, or is never triggered |
| `iterative-memory`        | State accumulated across iterations grows incorrectly, is forgotten too early, or pollutes future steps            |
| `failure-recovery`        | System cannot gracefully resume after a tool, model, or workflow failure                                           |

### `termination`

Failures when deciding to stop, exit cleanly, or hand off control at the end of
a session or task.

| Substage          | Definition                                                                                |
| ----------------- | ----------------------------------------------------------------------------------------- |
| `stop-condition`  | The agent stops too early, too late, or never, because stop criteria are wrong or missing |
| `unsafe-exit`     | The agent halts but leaves resources, state, or downstream agents in a bad state          |
| `handoff-on-exit` | Work is transferred to another agent or system incorrectly at the point of termination    |
