"""Generate a public-profile GitHub activity dashboard using only stdlib."""
import datetime as dt
import json
import os
from pathlib import Path
from urllib.request import Request, urlopen
from xml.sax.saxutils import escape

QUERY = '''query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) { contributionsCollection(from: $from, to: $to) {
    totalCommitContributions totalPullRequestContributions
    contributionCalendar { totalContributions weeks { contributionDays { date contributionCount } } }
  } }
}'''

def render(collection, today):
    calendar = collection['contributionCalendar']
    days = {dt.date.fromisoformat(d['date']): d['contributionCount']
            for week in calendar['weeks'] for d in week['contributionDays']}
    # Do not count an unfinished current day as breaking a streak.
    cursor = today if days.get(today, 0) else today - dt.timedelta(days=1)
    streak = 0
    while days.get(cursor, 0) > 0:
        streak += 1
        cursor -= dt.timedelta(days=1)
    recent = [days.get(today - dt.timedelta(days=i), 0) for i in reversed(range(30))]
    peak = max(1, max(recent))
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="960" height="310" viewBox="0 0 960 310" role="img" aria-label="GitHub activity dashboard">',
             '<rect x="1" y="1" width="958" height="308" rx="15" fill="#0d1117" stroke="#303b48"/>',
             '<g font-family="monospace">']
    def text(x, y, value, size=13, color='#9daabd', extra=''):
        parts.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" {extra}>{escape(str(value))}</text>')
    text(25, 30, '● LIVE TELEMETRY / 365D', 14, '#31d6a3')
    text(935, 30, today.isoformat()+' UTC', 12, extra='text-anchor="end"')
    metrics = [('CONTRIBUTIONS', calendar['totalContributions']), ('VISIBLE COMMITS', collection['totalCommitContributions']), ('VISIBLE PRS', collection['totalPullRequestContributions']), ('CURRENT STREAK / DAYS', streak)]
    for i, (label, value) in enumerate(metrics):
        x = 24 + 232*i
        parts.append(f'<rect x="{x}" y="47" width="216" height="80" rx="8" fill="#161d27" stroke="#293544"/>')
        text(x+13, 70, label, 11)
        text(x+13, 108, f'{value:,}', 30, '#f0f6fc', 'font-weight="bold"')
    text(25, 155, 'CONTRIBUTION ACTIVITY / LAST 30 DAYS', 12, '#31d6a3')
    text(935, 155, f'{sum(recent):,} total / peak {max(recent):,}', 12, extra='text-anchor="end"')
    for y in (174, 220, 266):
        parts.append(f'<path d="M25 {y}H935" stroke="#27313d" stroke-dasharray="4 5"/>')
    for i, count in enumerate(recent):
        h = max(2, round(90*count/peak))
        x = 26 + i*30.4
        color = '#31d6a3' if count else '#26313d'
        parts.append(f'<rect x="{x:.1f}" y="{266-h}" width="22" height="{h}" rx="3" fill="{color}"><title>{today-dt.timedelta(days=29-i)}: {count}</title></rect>')
    text(25, 291, (today-dt.timedelta(days=29)).isoformat(), 11)
    text(935, 291, today.isoformat(), 11, extra='text-anchor="end"')
    parts.append('</g></svg>')
    return '\n'.join(parts)

def main():
    now = dt.datetime.now(dt.timezone.utc)
    start = (now-dt.timedelta(days=364)).replace(hour=0, minute=0, second=0, microsecond=0)
    variables = {'login': os.environ['GITHUB_USER'], 'from': start.isoformat(), 'to': now.isoformat()}
    req = Request('https://api.github.com/graphql', data=json.dumps({'query': QUERY, 'variables': variables}).encode(), headers={'Authorization': 'Bearer '+os.environ['GH_TOKEN'], 'Content-Type': 'application/json', 'User-Agent': 'morim-profile-telemetry'})
    with urlopen(req, timeout=30) as response:
        result = json.load(response)
    if result.get('errors') or not result.get('data', {}).get('user'):
        raise RuntimeError('GitHub GraphQL did not return usable contribution data')
    collection = result['data']['user']['contributionsCollection']
    out = Path('dist/telemetry.svg')
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(collection, now.date()), encoding='utf-8')

if __name__ == '__main__':
    main()
