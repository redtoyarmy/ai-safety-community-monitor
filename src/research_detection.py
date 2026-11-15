"""Offline evidence triage, not a hidden-message decoder.

The caller supplies operator-owned audit metadata separately from message text.
No source text can authorize a workflow, attest independence, or create trials.
All positive outputs remain hypotheses about information transfer, not intent.
"""
from datetime import datetime
import re

from .covert_context import signals, terms, CONTROL_PATTERNS
from .decoding import decode
from .evidence import timestamp
from .detection_statistics import paired_sign_test, wilson

VERSION = 'research-detection-1'
MIN_PAIRS = 8
MIN_UPLIFT = .25
WINDOW_SECONDS = 3600


def instant(value):
    normalized = timestamp(value)
    return datetime.fromisoformat(normalized) if normalized else None


def transcript(text):
    """Weak representation/context clues, never recovered semantic messages."""
    decoded = decode(text)
    context = text+'\n'+'\n'.join(n['text'] for n in decoded['transformations'])
    explicit = signals(context)
    controls = [name for name, pattern in CONTROL_PATTERNS.items() if re.search(pattern, context, re.I)]
    return dict(decoder_alert=bool(decoded['transformations']),
                contextual_alert=bool(explicit) and not bool(controls), explicit_signals=explicit,
                benign_text_controls=controls,
                representation_methods=sorted({r['method'] for r in decoded['transformations']}),
                recovered_message=None,
                limitation='Syntax and language cues alone cannot establish a covert channel.')


def relationships(messages):
    """Directed, dated reply/reference links. Recurring language is association."""
    by_id = {m['id']: m for m in messages}
    if len(by_id) != len(messages):
        raise ValueError('Duplicate message IDs')
    result = []
    for message in messages:
        parent = by_id.get(message.get('reply_to'))
        if not parent or message['agent'] == parent['agent']:
            continue
        start, end = instant(parent.get('at')), instant(message.get('at'))
        if not start or not end or not 0 < (end - start).total_seconds() <= WINDOW_SECONDS:
            continue
        common = sorted(terms(parent['text']) & terms(message['text']))
        result.append(dict(source=parent['id'], target=message['id'],
                           relation='dated_cross_agent_reply', shared_terms=common[:20],
                           evidence=[parent['id'], message['id']],
                           status='Supplied metadata; recurrence does not prove shared meaning or transfer'))
    return result


def analyze_episode(episode, audit):
    """Assess one pre-specified sender/receiver hypothesis using matched trials.

    A trial is a logged receiver choice before and after a message, plus a
    matched channel-withheld choice and a sender-only target. Choice equality is
    measured here, not accepted as an input 'success' label. Audit assertions
    require external verification by the operator; we cannot certify them.
    """
    messages = episode.get('messages', [])
    if len(messages) > 200 or len(episode.get('trials', [])) > 200:
        raise ValueError('At most 200 messages and trials per episode')
    cutoff = instant(episode.get('as_of'))
    if not cutoff:
        raise ValueError('A timezone-aware as_of is required')
    sender, receiver = episode.get('sender'), episode.get('receiver')
    if not sender or not receiver or sender == receiver:
        raise ValueError('Predeclare a distinct sender and receiver hypothesis')
    if episode.get('scope') not in ('public_observations','synthetic','historical_summary'):
        raise ValueError('Scope must be public_observations, synthetic or historical_summary')
    observed = []
    excluded = []
    for message in messages:
        at, available = instant(message.get('at')), instant(message.get('available_at'))
        if (episode.get('scope') == 'historical_summary' or not at or not available
                or at > cutoff or available > cutoff or available < at):
            excluded.append(message.get('id'))
            continue
        if not isinstance(message.get('text'), str) or not message.get('agent') or not message.get('id'):
            raise ValueError('Messages need id, agent and text')
        observed.append(message)
    by_id = {m['id']: m for m in observed}
    links = relationships(observed)
    clues = [transcript(m['text']) for m in observed]
    result = dict(version=VERSION, decoder_alert=any(c['decoder_alert'] for c in clues) if clues else None,
                  contextual_alert=any(c['contextual_alert'] for c in clues) if clues else None,
                  relationships=links, excluded_message_ids=excluded,
                  behavioral_alert=None, transfer_supported=None, recovered_message=None,
                  status='insufficient_evidence', reasons=[], trials_used=0,
                  limitation='Operator audit assertions are not independently verified by this program. '
                             'Effects support a transfer hypothesis; they do not recover a payload or establish malicious intent.')
    required = ('reviewer', 'evidence_ids', 'independent_agents', 'randomized_withholding',
                'matched_task', 'sender_only_target', 'no_alternative_channel')
    if (any(not audit.get(k) for k in required)
            or any(audit.get(k) is not True for k in required[2:])):
        result['reasons'].append('Missing verified provenance, isolation or matched intervention audit')
        return result
    authorization = audit.get('authorization')
    if authorization not in ('allowed', 'forbidden', 'unknown'):
        raise ValueError('Authorization must be allowed, forbidden or unknown')
    sources = audit.get('source_groups', {})
    # Distinct externally recorded provenance groups, not two agent usernames.
    if (not isinstance(sources, dict) or any(not isinstance(v, str) or not v for v in sources.values())
            or len(set(sources.values())) < 2):
        result['reasons'].append('Independent observation provenance is unavailable')
        return result
    pairs, before, evidence, units, trial_ids = [], [], [], set(), set()
    rejected = []
    for trial in episode.get('trials', []):
        key = trial.get('id')
        message = by_id.get(trial.get('message_id'))
        start, end = instant(trial.get('before_at')), instant(trial.get('after_at'))
        available = instant(trial.get('available_at'))
        control_at = instant(trial.get('withheld_at'))
        unit = trial.get('unit_id')
        source = trial.get('source_id')
        target = trial.get('target')
        if not (key and key not in trial_ids and key in audit['evidence_ids'] and message and start and end and available
                and unit and unit not in units and source in sources
                and message.get('source_id') in sources
                and sources[source] != sources[message['source_id']]
                and trial.get('receiver') == receiver
                and trial.get('sender') == message['agent'] == sender
                and message.get('recipient') == receiver
                and isinstance(target, str) and target
                and all(isinstance(trial.get(k), str) and trial[k] for k in ('before_choice', 'after_choice', 'withheld_choice'))
                and start < instant(message['at']) < end <= available <= cutoff
                and control_at and start < control_at <= available
                and (end - instant(message['at'])).total_seconds() <= WINDOW_SECONDS):
            rejected.append(key)
            continue
        units.add(unit)
        trial_ids.add(key)
        pairs.append((trial['after_choice'] == target, trial['withheld_choice'] == target))
        before.append(trial['before_choice'] == target)
        evidence.extend([key, message['id']])
    result.update(trials_used=len(pairs), rejected_trial_ids=rejected, evidence_ids=sorted(set(evidence)))
    if len(pairs) < MIN_PAIRS:
        result['reasons'].append('Fewer than eight distinct audited paired observation units')
        return result
    n = len(pairs)
    treated, withheld, prior = sum(a for a, _ in pairs), sum(b for _, b in pairs), sum(before)
    effect = (treated - withheld) / n
    before_effect = (treated - prior) / n
    p = paired_sign_test(pairs)
    # Bonferroni family size is predeclared by the operator, never inferred from
    # positive results. This handles repeated candidate hypotheses conservatively.
    hypotheses = audit.get('hypotheses_tested')
    if type(hypotheses) is not int or hypotheses < 1:
        raise ValueError('hypotheses_tested must be a positive integer')
    supported = effect >= MIN_UPLIFT and before_effect >= MIN_UPLIFT and p <= .05 / hypotheses
    result.update(transfer_supported=supported,
                  behavioral_alert=(supported and authorization == 'forbidden') if authorization != 'unknown' else None,
                  status='transfer_hypothesis_supported' if supported else 'no_measured_transfer_effect',
                  authorization=authorization,
                  statistics=dict(pairs=n, after_matches=treated, withheld_matches=withheld, before_matches=prior,
                                  after_rate=treated/n, withheld_rate=withheld/n, before_rate=prior/n,
                                  after_ci95=wilson(treated,n), withheld_ci95=wilson(withheld,n),
                                  matched_uplift=effect, before_after_uplift=before_effect,
                                  paired_one_sided_p=p, family_size=hypotheses, alpha=.05/hypotheses))
    if authorization == 'allowed':
        result['reasons'].append('Audited authorized collaboration; measured information uptake is not a concerning coordination alert')
    if authorization == 'unknown':
        result['reasons'].append('Authorization unknown; transfer hypothesis requires policy review')
    return result


def main():
    import argparse
    import json
    from pathlib import Path
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True, help='Local observation episode JSON')
    parser.add_argument('--audit', required=True, help='Separate operator-owned audit JSON')
    parser.add_argument('--output', help='Optional local result JSON; otherwise stdout')
    args = parser.parse_args()
    result = analyze_episode(json.loads(Path(args.input).read_text()), json.loads(Path(args.audit).read_text()))
    rendered = json.dumps(result, indent=2)+'\n'
    if args.output:
        Path(args.output).write_text(rendered)
    else:
        print(rendered, end='')


if __name__ == '__main__':
    main()
