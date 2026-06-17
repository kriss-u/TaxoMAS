## Lifecycle Origin

| Stage | Substage | Gemini CLI | Dify | Mastra | Agent Framework | AutoGen | Semantic Kernel | Total |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Initialization | Config or Params | 5 | 2 | 0 | 7 | 0 | 4 | 18 |
|  | Resource Loading | 10 | 2 | 0 | 3 | 0 | 1 | 16 |
|  | State Restoration | 1 | 0 | 0 | 1 | 1 | 1 | 4 |
| Planning | Goal Interpretation | 1 | 0 | 0 | 0 | 0 | 0 | 1 |
|  | Input Validation | 1 | 1 | 0 | 0 | 0 | 0 | 2 |
|  | Model Selection | 1 | 0 | 0 | 0 | 0 | 0 | 1 |
|  | Agent Routing | 2 | 0 | 0 | 0 | 1 | 1 | 4 |
| Tool Invocation | Tool Discovery | 3 | 1 | 0 | 2 | 0 | 1 | 7 |
|  | Argument Construction | 11 | 12 | 0 | 5 | 3 | 4 | 35 |
|  | Authorization | 2 | 0 | 0 | 0 | 0 | 0 | 2 |
|  | Result Parsing | 7 | 4 | 0 | 2 | 2 | 6 | 21 |
| Execution | Orchestration Error | 9 | 1 | 0 | 6 | 0 | 10 | 26 |
|  | Streaming Failure | 1 | 0 | 0 | 8 | 0 | 9 | 18 |
|  | Output Integrity | 1 | 2 | 0 | 4 | 0 | 2 | 9 |
|  | Response Postprocessing | 3 | 3 | 0 | 0 | 1 | 0 | 7 |
| Multi-Agent Coordination | Agent Graph Assembly | 2 | 0 | 0 | 1 | 1 | 0 | 4 |
|  | Shared Context | 2 | 1 | 0 | 2 | 0 | 0 | 5 |
|  | Handoff Policy | 1 | 0 | 0 | 1 | 0 | 3 | 5 |
| Output Validation | Data Fidelity | 0 | 0 | 0 | 1 | 0 | 0 | 1 |
| Feedback & Recovery | Retry Failure | 2 | 0 | 0 | 0 | 0 | 1 | 3 |
|  | Failure Recovery | 1 | 0 | 0 | 0 | 0 | 0 | 1 |
| Termination | Stop Condition | 1 | 0 | 0 | 0 | 0 | 0 | 1 |
|  | Handoff on Exit | 0 | 0 | 0 | 0 | 1 | 0 | 1 |
