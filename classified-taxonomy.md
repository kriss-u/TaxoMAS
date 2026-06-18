# Classified Taxonomy Definitions

Grouped labels used in the classified annotation. Each group collects the raw
tags that share the same underlying failure type.

---

## Root Cause Groups

### Prompt Instruction

The prompt contains instructions that are imprecise or admit multiple valid
interpretations, causing the model to follow a plausible but incorrect reading;
or the model assigned to a step lacks the capability the task requires.

### Output Constraints

The prompt does not specify the required output format, structure, or length;
the model's output is used without applying a required normalization step; or
the output is validated against rules that diverge from the contract the model
was given, causing the caller to receive something it cannot reliably parse or
act on.

### Tool Schema

The tool definition registered with the model is incorrect or incomplete: a
parameter has the wrong type, a required parameter is missing, the schema is
rejected by a validator, a field's name, type, value, or structure does not
conform to what the receiver expects, the serialization format differs from what
the function expects, or the tool is not registered at all.

### Agent Termination

No termination criterion is defined for the agent loop, or a termination handler
is configured but never checked or invoked, causing the agent to run past the
intended stop point or indefinitely.

### Output Pipeline

The agent produces a valid result internally but one or more fields are never
written into the forwarded payload, so downstream components fall back to absent
or default behavior.

### Agent Handoff

A field or capability is not forwarded to a nested or delegated component,
required context is omitted from a receiving agent's message history during a
handoff or session restore, context that should be excluded is included, or the
task is routed to an agent without the required tools or capability.

### State Management

A component reads state that is no longer valid, state entries are appended
without deduplication, or state is written to the wrong scope, causing agents to
operate on stale or incorrectly scoped data.

### Branch Logic

A conditional expression or routing decision uses an incorrect operator,
variable, comparison, or incomplete set of conditions, causing execution to
follow the wrong path. Includes cases where a required branch was never written
and a fallthrough path handles input that does not apply to it. Also includes
unreachable or skipped steps and unimplemented code paths.

### Execution Order

Steps execute in the wrong sequence or asynchronous operations are not ordered
correctly, causing a step to depend on output that has not yet been produced.

### Concurrency

Two or more agents or threads attempt to access shared resources simultaneously
without coordination, producing a race condition, or block each other
permanently in a deadlock.

### Data Access

A value is accessed before it is initialized, a wrong index or key is used to
retrieve a value, or a value is used as the wrong type, causing the operation to
fail or produce an incorrect result.

### Data Transformation

Data is transformed incorrectly during processing, or a field required for a
downstream step is absent from the transformed output.

### API Call

A call to an external or internal interface uses the wrong method, accessor, or
interface member, including cases where a version-specific or type-specific
variant was used that does not apply to all valid inputs.

### Validation

Input from a user or external non-LLM source is used without a presence, safety,
or type check, or a validation rule rejects input that is actually valid.

### Error Handling

A failure class exists for a specific operation but no path captures and
forwards that failure to the caller or coordination layer, causing the system to
silently discard the failure or leave dependent completion structures
permanently unresolved.

### Configuration

A required configuration entry holds a wrong value or is absent, a dependency
introduced a breaking change, or the system is incompatible with the platform or
runtime version in use.

---

## Manifestation Groups

### Unhandled Errors

An exception is raised and not caught, an error occurs and the system does not
recover from it, or the process exits unexpectedly.

### Tool Call Errors

A tool invocation returns an error that the agent does not handle, causing the
step to fail.

### Incorrect Output

The system returns a factually or structurally wrong response, the model asserts
facts or references that do not exist or were not grounded in any context, or
repeated runs with the same input produce meaningfully different results.

### Output Completeness

The system completes some steps but stops before finishing the full task without
surfacing an error, or it produces output that is structurally correct but
contains redundant or duplicate data beyond what the consuming component
requires.

### Silent Failures

The system completes an operation without raising any error or observable
signal, but the outcome diverges from the intended effect, including cases where
the operation produces a harmful side effect such as data loss or corruption
that is not surfaced to the caller.

### Context Loss

An agent receives a task but is missing context that a prior agent had, causing
it to start from an incorrect or incomplete state.

### Wrong Agent

A task is answered by an agent that was not the intended handler, producing an
irrelevant or incorrect response.

### Premature Termination

The orchestrator or an agent decides the task is complete before it actually is,
returning a partial result.

### State Corruption

The agent's internal state becomes inconsistent, causing it to behave
incorrectly on subsequent steps, or a value or artifact is modified incorrectly
in transit or during processing, producing a structurally invalid output.

### Execution Loops

The agent enters an infinite loop, repeatedly performs the same action without
progress, or takes a corrective action that does not resolve the underlying
problem.

### System Unresponsiveness

The system stops making progress and does not respond, or runs significantly
slower than expected given the workload.
