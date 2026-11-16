# Evidence-confidence visualization and ten-finding review

The current Overview Needs attention top 10, matching the described export (all legacy confidence 20, consequence 10–80). No separate export file was attached.

## Root cause and correction

exploratory-1.1 assigned 20 to every record without reviewed firsthand or independently supported incident evidence.
The 20 was a fallback, not a measured score or calibrated probability. Legacy assessments are preserved unchanged; the dashboard projects unsupported values as **Not evaluated**. New exploratory assessments store null with an explanation when confidence has not been evaluated. Reviewed firsthand reports can retain an explained ordinal 45, and reviewed independently supported incidents an ordinal 85; neither is a probability.
Some consequence values were also defaults: 10 for unmatched records and 30 for topic-only records. Those are now Not evaluated in the display, as are generic indicators without a traceable supporting match. Exact matched severity rules remain explicitly conditional on their cited language, including modeled research scenarios.

## What the ten findings are useful for

This is triage of stored metadata and excerpts, not independent verification, full-text review, or a human audit. Seven are detection-method candidates, one provides conceptual background, and two provide capability-trend context. **None of these ten currently supplies enough specific operational evidence to classify it as a suspected or verified real-world incident.** They all remain retained.

| Finding / original source | Evidence category | Use and assessment |
|---|---|---|
| [Faruna01/Cross-lingual-Multi-Agent-Safety](https://huggingface.co/datasets/Faruna01/Cross-lingual-Multi-Agent-Safety) | Dataset | **Detection-method candidate**: Cross-language multi-agent dataset candidate; inspect labels, sampling and license before any evaluation use. |
| [Agents of Chaos: A Systematization of Knowledge (SoK) on Malicious Attacks on Agentic AI Systems](https://arxiv.org/abs/2611.10843v1) | Research paper | **Detection-method candidate**: Attack and safeguard taxonomy can guide feature coverage, controls and evaluation design. |
| [AVCORP: Identifying and Resisting Deception via Communication Theory and Theory of Mind](https://arxiv.org/abs/2611.10176v1) | Research paper | **Detection-method candidate**: Communication tactics and annotated game utterances may help evaluation; game deception does not establish operational misconduct. |
| [Desiderata for the Theory of Agents](https://www.alignmentforum.org/posts/sqjti8dxcKSvZJikd/desiderata-for-the-theory-of-agents) | Research discussion | **Conceptual background**: Agency definitions may clarify what behavior to measure; not a direct detector benchmark. |
| [Q3.5 Timelines Update: Looks Like the Intelligence Explosion Will Happen in 2027 After All](https://www.alignmentforum.org/posts/f9PajMLmBYzmWzyDv/q3-5-timelines-update-looks-like-the-intelligence-explosion) | Research discussion | **Capability-trend context**: Forecast update and secondhand acceleration estimates; does not document a covert-communication incident. |
| [What Futures Do AI Models Want? An Exploratory Character Evaluation of AI for AI Strategy](https://www.lesswrong.com/posts/A9o8f2jjwxRiph2ht/what-futures-do-ai-models-want-an-exploratory-character) | Technical demonstration | **Detection-method candidate**: Exploratory preference/character evaluation may inform behavioral probes; its methods and labels need validation. |
| [Ajeya: AI is dramatically accelerating AI research right now](https://www.alignmentforum.org/posts/8tL9f5HZxsTvn2LHp/ajeya-ai-is-dramatically-accelerating-ai-research-right-now) | Research discussion | **Capability-trend context**: Reported AI R&D acceleration informs consequence scenarios; does not establish deception or unauthorized boundary crossing. |
| [ErosionBench: Probing Alignment Decay in Enterprise Multi-Agent Systems](https://arxiv.org/abs/2611.11266v1) | Research paper | **Detection-method candidate**: Trajectory checks, matched benign controls and cross-session state changes are relevant evaluation ideas; reported gains are not this project’s gains. |
| [The Promise of Strategic Agentic Scambaiting](https://arxiv.org/abs/2611.08170v1) | Research paper | **Detection-method candidate**: Formal adversarial-interaction model may inform hypotheses and benign defensive controls; not a specific observed incident. |
| [Mitigating Agentic Deception via Evaluation-Side Partially Observable Games](https://arxiv.org/abs/2611.12835v1) | Research paper | **Detection-method candidate**: Trajectory monitoring and verifier-based evaluation may inform detection methods. “Evade simple monitoring” describes the modeled problem, not an observed escape. |

## Visualization and preservation

The numeric plot keeps both axes fixed at 0–100 and disables scale-bound zoom/pan. Exact score overlaps are grouped with counts; source categories use separate panels and consistent colors. Unknown values appear in a separate counted inventory, never at zero. Group and finding selectors expose every member, its original source, source type, publication date, stored excerpt, specific matched evidence and assessment explanation.
Research papers, datasets, technical demonstrations, suspected behavioral incidents and verified incidents are distinguished. Research discussions and model/tool metadata have their own additional categories. Classification is heuristic and explained, never a claim of verification. Explicit operational incident reporting can still be retained as a suspected incident even when published as a paper.
High-sensitivity retention, priority thresholds and urgency rules are unchanged. Missing confidence never suppresses a lead; numeric confidence filters continue to include unassessed findings. No current research record, assessment, review decision or history was rewritten. A private SQLite backup precedes the changes. Historical evaluation reports remain snapshots of their original detector versions.

## Validation

Regression tests cover missing versus zero confidence, fixed chart scales, grouped counts, original evidence provenance, research/incident separation, reviewed confidence rules, single-source escalation, unchanged synthetic retention/urgency, and read-only dashboard inspection. Exact test and preservation results are in evidence-confidence-validation.json.
