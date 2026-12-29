"""Render a rolling 52-week chart from the public GitHub profile calendar."""
from datetime import date, timedelta
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen
import re


class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}
        self.levels = {}
        self.counts = {}
        self.tooltip = None

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if tag == 'td' and fields.get('data-date'):
            self.levels[fields['id']] = int(fields['data-level'])
            self.days[fields['id']] = date.fromisoformat(fields['data-date'])
        if tag == 'tool-tip':
            self.tooltip = fields.get('for')

    def handle_data(self, data):
        if self.tooltip:
            match = re.match(r'(No|[0-9,]+) contributions?\b', data.strip())
            if match:
                value = match[1].replace(',', '')
                self.counts[self.tooltip] = 0 if value == 'No' else int(value)

    def handle_endtag(self, tag):
        if tag == 'tool-tip':
            self.tooltip = None


def read_calendar():
    request = Request('https://github.com/users/Adeel450/contributions',
                      headers={'Accept-Language': 'en-US', 'User-Agent': 'Adeel450-profile'})
    parser = Calendar()
    with urlopen(request, timeout=30) as response:
        parser.feed(response.read().decode())
    data = {day: parser.counts[key] for key, day in parser.days.items()}
    return {day: (data[day], parser.levels[key]) for key, day in parser.days.items()}


def calendar_svg(days):
    start, end = min(days), max(days)
    origin = start - timedelta(days=(start.weekday()+1) % 7)
    colors = ['#1b3256', '#295acc', '#398cff', '#54beff', '#94efff']
    total = sum(count for count, level in days.values())
    content = [f'''<path d="M40 403H960" stroke="#30476a"/>
<text x="40" y="452" fill="#f1f7ff" font-size="27" font-weight="bold">{total:,} contributions in the last year</text>
<text x="960" y="451" fill="#a3bada" text-anchor="end" font-size="18">As of {end:%d %b %Y}</text>''']
    def label(x, y, value):
        content.append(f'<text x="{x}" y="{y}" fill="#a9c0e5" font-size="16">{value}</text>')

    for row, name in [(1,'Mon'), (3,'Wed'), (5,'Fri')]:
        label(39, 523 + row*17, name)
    for day, (count, level) in sorted(days.items()):
        week, row = divmod((day-origin).days, 7)
        x, y = 90 + week*16.45, 511 + row*17
        if day.day == 1 and x < 924:
            label(round(x), 494, day.strftime('%b'))
        content.append(f'<rect x="{x:.1f}" y="{y}" rx="3" width="13.5" height="14" fill="{colors[level]}">'
                       f'<title>{day:%d %b %Y} · {count}</title></rect>')
    label(40, 670, 'Daily contributions')
    label(748, 670, 'Less')
    for i, color in enumerate(colors):
        content.append(f'<rect x="{797+i*21}" y="657" width="15" height="15" rx="3" fill="{color}"/>')
    label(908, 670, 'More')
    return '\n'.join(content)


def render(data):
    end = max(data)
    start = end - timedelta(days=363)
    counts = [data[start + timedelta(days=i)][0] for i in range(364)]
    weekly = [sum(counts[i:i+7]) for i in range(0, 364, 7)]
    streak = best = 0
    for count in counts:
        streak = streak + 1 if count else 0
        best = max(best, streak)
    metrics = [(sum(counts), 'Contributions'), (sum(n > 0 for n in counts), 'Active days'),
               (best, 'Best streak · days'), (max(weekly), 'Best week')]
    end = start + timedelta(days=363)
    period = f'{start:%d %b %Y} – {end:%d %b %Y}'
    svg = [f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 700" width="1000" height="700" font-family="Arial,sans-serif">
<title>Weekly GitHub activity · {period}</title>
<desc>{sum(counts)} contributions across {metrics[1][0]} active days. Longest streak in this period was {best} days.</desc>
<defs>
<linearGradient id="bg" x2="1" y2=".5"><stop stop-color="#091326"/><stop offset="1" stop-color="#0d2046"/></linearGradient>
<linearGradient id="bar" x2="0" y2="1"><stop stop-color="#8edfff"/><stop offset=".45" stop-color="#4b92ff"/><stop offset="1" stop-color="#3259de"/></linearGradient>
<pattern id="dots" width="16" height="16" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r=".8" fill="#88b9ff" opacity=".16"/></pattern>
</defs>
<style>
@media(prefers-reduced-motion:no-preference){{
.bar{{transform-origin:0 342px;animation:rise .65s ease-out backwards}}
@keyframes rise{{from{{transform:scaleY(.4)}}to{{transform:scaleY(1)}}}}
}}
</style>
<rect width="1000" height="700" rx="20" fill="url(#bg)"/>
<path d="M38 49h10l7-17 10 30 8-19 5 6h11" fill="none" stroke="#72cfff" stroke-width="4" stroke-linejoin="round" stroke-linecap="round"/>
<text x="104" y="56" fill="#eef5ff" font-size="28" font-weight="bold">GitHub activity</text>
<text x="960" y="54" fill="#aac4ed" text-anchor="end" font-size="20">{period}</text>
<path d="M40 81H960" stroke="#263e67"/>
<rect x="40" y="198" width="920" height="144" fill="url(#dots)"/>''']
    for i,(value,label) in enumerate(metrics):
        x = 40 + i*240
        if i:
            svg.append(f'<path d="M{x-30} 106v65" stroke="#2a436b"/>')
        svg.append(f'<text x="{x}" y="142" font-size="46" font-weight="bold" fill="#ecf5ff">{value:,}</text>'
                   f'<text x="{x}" y="173" font-size="20" fill="#a5bfee">{label}</text>')
    peak = max(1,max(weekly))
    for y in [206,274,342]:
        svg.append(f'<path d="M40 {y}H960" stroke="#28416c" stroke-dasharray="4 6"/>')
    for i,total in enumerate(weekly):
        day = start + timedelta(days=i*7)
        x = 40 + i*17.75
        h = max(4,round(136*total/peak))
        fill = 'url(#bar)' if total else '#304771'
        svg.append(f'<rect class="bar" style="animation-delay:{i*12}ms" x="{x}" y="{342-h}" width="12" height="{h}" rx="3" fill="{fill}"><title>{day:%d %b} · {total}</title></rect>')
        if i%8 == 0:
            svg.append(f'<text x="{x}" y="375" font-size="17" fill="#9eb6db">{day:%d %b}</text>')
    svg.append(calendar_svg(data))
    svg.append('</svg>')
    return '\n'.join(svg)


if __name__ == '__main__':
    Path('assets/contributions.svg').write_text(render(read_calendar()), encoding='utf-8')
