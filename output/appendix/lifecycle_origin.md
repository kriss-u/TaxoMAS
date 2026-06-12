## Lifecycle Origin

| Stage | Substage | Gemini CLI | Dify | Mastra | Agent Framework | AutoGen | Semantic Kernel | Total |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Initialization | Config or Params | 5 | 2 | 2 | 7 | 0 | 4 | 20 |
|  | Resource Loading | 10 | 2 | 3 | 3 | 0 | 1 | 19 |
|  | State Restoration | 1 | 0 | 1 | 1 | 1 | 1 | 5 |
| Planning | Goal Interpretation | 1 | 0 | 1 | 0 | 0 | 0 | 2 |
|  | Input Validation | 1 | 1 | 2 | 0 | 0 | 0 | 4 |
|  | Model Selection | 1 | 0 | 0 | 0 | 0 | 0 | 1 |
|  | Agent Routing | 2 | 0 | 2 | 0 | 1 | 1 | 6 |
| Tool Invocation | Tool Discovery | 3 | 1 | 1 | 2 | 0 | 1 | 8 |
|  | Argument Construction | 11 | 12 | 25 | 5 | 3 | 4 | 60 |
|  | Authorization | 2 | 0 | 0 | 0 | 0 | 0 | 2 |
|  | Result Parsing | 7 | 4 | 10 | 2 | 2 | 6 | 31 |
| Execution | Orchestration Error | 9 | 1 | 10 | 6 | 0 | 10 | 36 |
|  | Streaming Failure | 1 | 0 | 14 | 8 | 0 | 9 | 32 |
|  | Async Timing Error | 0 | 0 | 2 | 0 | 0 | 0 | 2 |
|  | Concurrency Error | 0 | 0 | 1 | 0 | 0 | 0 | 1 |
|  | Output Integrity | 1 | 2 | 5 | 4 | 0 | 2 | 14 |
|  | Response Postprocessing | 3 | 3 | 15 | 0 | 1 | 0 | 22 |
| Multi-Agent Coordination | Agent Graph Assembly | 2 | 0 | 1 | 1 | 1 | 0 | 5 |
|  | Shared Context | 2 | 1 | 10 | 2 | 0 | 0 | 15 |
|  | Handoff Policy | 1 | 0 | 2 | 1 | 0 | 3 | 7 |
| Output Validation | Data Fidelity | 0 | 0 | 1 | 1 | 0 | 0 | 2 |
| Feedback & Recovery | Retry Failure | 2 | 0 | 2 | 0 | 0 | 1 | 5 |
|  | Failure Recovery | 1 | 0 | 0 | 0 | 0 | 0 | 1 |
| Termination | Stop Condition | 1 | 0 | 1 | 0 | 0 | 0 | 2 |
|  | Handoff on Exit | 0 | 0 | 0 | 0 | 1 | 0 | 1 |
