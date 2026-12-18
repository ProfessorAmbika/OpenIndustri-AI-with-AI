"""AI decision-support agents for OpenIndustri-AI.

Agents
------
* ReadinessAgent      - recommends whether a trainee may go to site (ready /
                        supervised / not_ready / insufficient_evidence).
* CoachAgent          - personalised debrief and next steps after a session.
* CohortInsightsAgent - training-gap analytics across all trainees for admins.
* Narrator            - optional LLM that explains the agents' structured output
                        in plain language (English / Tamil / Hindi).

Design principles
-----------------
1. The verdict is produced by a deterministic, explainable, policy-driven agent
   that works fully offline. Every verdict lists the evidence, factor scores,
   safety gates and caps that produced it, so it can be audited.
2. A language model is OPTIONAL (``OI_AI_PROVIDER``). It only writes narrative
   text about an already-decided verdict; it can never change or upgrade it.
   Narratives whose ``verdictEcho`` does not match the verdict are discarded.
3. The agent only RECOMMENDS. A supervisor must sign off (endorse or override
   with justification) before any trainee is sent to site.
4. Only pseudonymous training data is ever sent to a model (no names,
   usernames or account ids).
"""
