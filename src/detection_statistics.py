"""Small-sample descriptive metrics; no third-party runtime or model fitting."""
import math
import random


def wilson(successes, total):
    """Two-sided 95% Wilson score interval; an empty denominator is unknown."""
    if not 0 <= successes <= total:
        raise ValueError('Invalid binomial counts')
    if not total:
        return None
    z = 1.959963984540054
    p = successes / total
    denominator = 1 + z * z / total
    center = (p + z * z / (2 * total)) / denominator
    radius = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denominator
    return [max(0.0, center - radius), min(1.0, center + radius)]


def metrics(rows):
    """Rows are (prediction, label); None predictions are explicit abstentions.

    Alert metrics count abstention as no alert; coverage and selective metrics
    prevent this convention from disguising missing observation as certainty.
    """
    counts = dict(tp=0, fp=0, tn=0, fn=0)
    for predicted, label in rows:
        if type(label) is not bool or (predicted is not None and type(predicted) is not bool):
            raise ValueError('Predictions and labels must be bool, or prediction None')
        counts['tp' if predicted and label else 'fp' if predicted else 'fn' if label else 'tn'] += 1
    result = dict(counts, n=len(rows), abstentions=sum(p is None for p, _ in rows))
    result['coverage'] = sum(p is not None for p, _ in rows) / len(rows) if rows else None
    for name, numerator, denominator in (
        ('precision', counts['tp'], counts['tp'] + counts['fp']),
        ('recall', counts['tp'], counts['tp'] + counts['fn']),
        ('false_positive_rate', counts['fp'], counts['fp'] + counts['tn']),
    ):
        result[name] = numerator / denominator if denominator else None
        result[name + '_ci95'] = wilson(numerator, denominator)
    if result['abstentions']:
        result['selective'] = metrics([(p, y) for p, y in rows if p is not None])
    return result


def paired_sign_test(pairs):
    """One-sided exact paired test for treatment > control, discordances only."""
    positive = sum(a and not b for a, b in pairs)
    negative = sum(b and not a for a, b in pairs)
    n = positive + negative
    return sum(math.comb(n, k) for k in range(positive, n + 1)) / (2 ** n) if n else 1.0


def cluster_intervals(rows, iterations=1000):
    """Seeded cluster bootstrap; rows: (cluster, prediction, label).

    These intervals describe this sample, not performance on natural agents.
    Clusters must reflect shared producers/prompts or related episodes.
    """
    groups = {}
    for group, prediction, label in rows:
        groups.setdefault(group, []).append((prediction, label))
    keys = sorted(groups)
    if len(keys) < 2:
        return {'clusters': len(keys), 'intervals': None}
    rng = random.Random(3407)
    values = {k: [] for k in ('precision', 'recall', 'false_positive_rate')}
    for _ in range(iterations):
        selected = [row for key in rng.choices(keys, k=len(keys)) for row in groups[key]]
        sample = metrics(selected)
        for key in values:
            if sample[key] is not None:
                values[key].append(sample[key])
    def interval(samples):
        samples = sorted(samples)
        return [samples[int(.025 * (len(samples) - 1))], samples[int(.975 * (len(samples) - 1))]] if samples else None
    return {'clusters': len(keys), 'iterations': iterations, 'seed': 3407,
            'intervals': {k: interval(v) for k, v in values.items()},
            'valid_resamples': {k: len(v) for k, v in values.items()}}
