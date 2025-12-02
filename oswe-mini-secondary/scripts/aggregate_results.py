import json
import os

ROOT = os.path.dirname(__file__)
RESULTS_ROOT = os.path.join(ROOT, '..', 'results')
POST_FILE = os.path.join(RESULTS_ROOT, 'results_post.json')
OUT_FILE = os.path.join(RESULTS_ROOT, 'aggregated_metrics.json')

def main():
    with open(POST_FILE) as f:
        data = json.load(f)

    res = data.get('results', [])
    total = len(res)
    successes = 0
    retry_attempts = []
    times = []
    for r in res:
        if r.get('scenario') in ('healthy','retry','idempotency'):
            if r.get('success') or r.get('same_id'):
                successes += 1
        if 'attempts' in r:
            retry_attempts.append(r['attempts'])
        if 'time_ms' in r:
            times.append(r['time_ms'])

    success_rate = successes / total if total > 0 else 0
    avg_retries = sum(retry_attempts) / len(retry_attempts) if retry_attempts else 0
    p50 = times[int(len(times)*0.5)] if times else 0
    p95 = times[int(len(times)*0.95)] if times else 0

    out = {
        'total_scenarios': total,
        'success_rate': success_rate,
        'avg_retries': avg_retries,
        'p50_time_ms': p50,
        'p95_time_ms': p95
    }

    with open(OUT_FILE,'w') as fo:
        json.dump(out, fo, indent=2)

    print('Wrote aggregated_metrics.json')


if __name__ == '__main__':
    main()
