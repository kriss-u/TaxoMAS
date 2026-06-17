## Lifecycle Origin

| Stage | Substage | Gemini CLI | Dify | Mastra | Agent Framework | AutoGen | Semantic Kernel | Total |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Initialization | Config or Params | 0 | 2 | 2 | 7 | 0 | 4 | 15 |
|  | Resource Loading | 0 | 2 | 3 | 3 | 0 | 1 | 9 |
|  | State Restoration | 0 | 0 | 1 | 1 | 1 | 1 | 4 |
| Planning | Goal Interpretation | 0 | 0 | 1 | 0 | 0 | 0 | 1 |
|  | Input Validation | 0 | 1 | 2 | 0 | 0 | 0 | 3 |
|  | Agent Routing | 0 | 0 | 2 | 0 | 1 | 1 | 4 |
| Tool Invocation | Tool Discovery | 0 | 1 | 1 | 2 | 0 | 1 | 5 |
|  | Argument Construction | 0 | 12 | 25 | 5 | 3 | 4 | 49 |
|  | Result Parsing | 0 | 4 | 10 | 2 | 2 | 6 | 24 |
| Execution | Orchestration Error | 0 | 1 | 10 | 6 | 0 | 10 | 27 |
|  | Streaming Failure | 0 | 0 | 14 | 8 | 0 | 9 | 31 |
|  | Async Timing Error | 0 | 0 | 2 | 0 | 0 | 0 | 2 |
|  | Concurrency Error | 0 | 0 | 1 | 0 | 0 | 0 | 1 |
|  | Output Integrity | 0 | 2 | 5 | 4 | 0 | 2 | 13 |
|  | Response Postprocessing | 0 | 3 | 15 | 0 | 1 | 0 | 19 |
| Multi-Agent Coordination | Agent Graph Assembly | 0 | 0 | 1 | 1 | 1 | 0 | 3 |
|  | Shared Context | 0 | 1 | 10 | 2 | 0 | 0 | 13 |
|  | Handoff Policy | 0 | 0 | 2 | 1 | 0 | 3 | 6 |
| Output Validation | Data Fidelity | 0 | 0 | 1 | 1 | 0 | 0 | 2 |
| Feedback & Recovery | Retry Failure | 0 | 0 | 2 | 0 | 0 | 1 | 3 |
| Termination | Stop Condition | 0 | 0 | 1 | 0 | 0 | 0 | 1 |
|  | Handoff on Exit | 0 | 0 | 0 | 0 | 1 | 0 | 1 |
