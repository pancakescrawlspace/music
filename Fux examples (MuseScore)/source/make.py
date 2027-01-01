#!/usr/bin/env python3
"""Make the MuseScore files from fux.txt.

    python3 make.py            all examples
    python3 make.py 3 12       only Figs. 3 and 12 (footnotes: python3 make.py "note 20")
    python3 make.py --check    only check the source

Needs MuseScore 4 (set MSCORE to its program if it is not in /Applications).
"""
import json, os, re, subprocess, sys, tempfile
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
MSCORE = os.environ.get('MSCORE', '/Applications/MuseScore 4.app/Contents/MacOS/mscore')
HALF_NOTES_PER_MINUTE = 80

# first figure, first page, folder, heading
CHAPTERS = [
    (1, 20, '0 Dialogue', 'Dialogue'),
    (4, 27, '1.1 Two voices, Note against Note', 'Two voices: Note against Note'),
    (24, 41, '1.2 Two voices, Second Species', 'Two voices: Second Species'),
    (47, 50, '1.3 Two voices, Third Species', 'Two voices: Third Species'),
    (61, 55, '1.4 Two voices, Fourth Species', 'Two voices: Fourth Species'),
    (82, 64, '1.5 Two voices, Fifth Species', 'Two voices: Fifth Species'),
    (90, 72, '2.1 Three voices, Note against Note', 'Three voices: Note against Note'),
    (120, 86, '2.2 Three voices, Half notes', 'Three voices: Half notes against whole notes'),
    (130, 92, '2.3 Three voices, Quarter notes', 'Three voices: Quarter notes against whole notes'),
    (135, 94, '2.4 Three voices, The Ligature', 'Three voices: The Ligature'),
    (154, 104, '2.5 Three voices, Florid', 'Three voices: Florid Counterpoint'),
    (160, 110, '3.1 Four voices, Note against Note', 'Four voices: Note against Note'),
    (173, 117, '3.2 Four voices, Half notes', 'Four voices: Half notes against whole notes'),
    (177, 120, '3.3 Four voices, Quarter notes', 'Four voices: Quarter notes against whole notes'),
    (187, 127, '3.4 Four voices, The Ligature', 'Four voices: The Ligature'),
    (200, 135, '3.5 Four voices, Florid', 'Four voices: Florid Counterpoint'),
]
LEN = {'b': 16, 'w': 8, 'h': 4, 'q': 2, 'e': 1}                       # in eighths
TYPE = {'b': 'breve', 'w': 'whole', 'h': 'half', 'q': 'quarter', 'e': 'eighth'}
CLEF = {'G': ('G', 2, 0), 'G8': ('G', 2, -1), 'F': ('F', 4, 0)}
TOKEN = re.compile(r'^(r|s|[a-g](?:##|#|bb?)?\d\*?(?:\+[a-g](?:##|#|bb?)?\d\*?)*)([bwhqe])(\.?)(~?)$')
PITCH = re.compile(r'^([a-g])(#|b|)(\d)(\*?)$')


def parse(path):
    figs, cur = [], None
    for no, line in enumerate(open(path, encoding='utf-8'), 1):
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        m = re.match(r'^\[(.+?)\] p\.(\d+) (cut|3/2|free|missing)$', line)
        if m:
            cur = dict(id=m[1], page=int(m[2]), meter=m[3], texts={}, notes=[], staves=[])
            figs.append(cur)
        elif line[0] == '@':
            m = re.match(r'^@(\d+)\.(\d+) (.+)$', line)
            cur['texts'][int(m[1]), int(m[2])] = m[3]
        elif line[0] == '!':
            cur['notes'].append(line[1:].strip())
        else:
            head, music = line.split(':', 1)
            double, bars = set(), []
            for part in re.split(r'(\|\|?)', music):
                if part == '||':
                    double.add(len(bars))
                elif part != '|':
                    bars.append([token(t, no) for t in part.split()])
            if head.strip() == '+':
                cur['staves'][-1]['voices'].append(bars)
            else:
                clef, name = head.split()
                cur['staves'].append(dict(clef=clef, name='' if name == '-' else name, voices=[bars]))
                cur['double'] = double
    return figs


def token(t, line):
    m = TOKEN.match(t)
    if not m:
        sys.exit(f'fux.txt line {line}: cannot read "{t}"')
    what, d, dot, tie = m.groups()
    ps = [] if what in 'rs' else [PITCH.match(p).groups() for p in what.split('+')]
    return dict(kind=what if what in 'rs' else 'n', pitches=ps, type=d, dot=bool(dot), tie=bool(tie),
                len=LEN[d] * (3 if dot else 2) // 2)


def check(fig):
    """The bars of all voices must have the same lengths; ties must join equal notes."""
    bad = []
    lens = [[sum(n['len'] for n in bar) for bar in v] for s in fig['staves'] for v in s['voices']]
    if any(l != lens[0] for l in lens):
        bad.append(f'bar lengths differ: {lens}')
    normal = {'cut': 8, '3/2': 12}.get(fig['meter'])
    if normal and lens and any(x != normal for i, x in enumerate(lens[0])
                               if not (x == 16 and i + 1 in fig['double'] | {len(lens[0])})):
        bad.append(f'bars of the wrong length: {lens[0]}')
    for s in fig['staves']:
        for v in s['voices']:
            notes = [n for bar in v for n in bar]
            for a, b in zip(notes, notes[1:]):
                if a['tie'] and [p[:3] for p in a['pitches']] != [p[:3] for p in b['pitches']]:
                    bad.append(f'tie between different notes: {a["pitches"]} {b["pitches"]}')
    return bad


def chapter(fig):
    if fig['id'].isdigit():
        return [c for c in CHAPTERS if c[0] <= int(fig['id'])][-1]
    return [c for c in CHAPTERS if c[1] <= fig['page']][-1]


def names(fig):
    n = fig['id']
    if n.isdigit():
        return f'Fig {int(n):03d}', f'Fig. {n}'
    m = re.match(r'note (\d+)(\w?)$', n)
    return f'Footnote p{int(m[1]):03d}{m[2]}', f'Footnote on p. {m[1]}' + (f' ({m[2]})' if m[2] else '')


def musicxml(fig):
    o = []
    title = names(fig)[1]
    o.append('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE score-partwise PUBLIC '
             '"-//Recordare//DTD MusicXML 4.0 Partwise//EN" "http://www.musicxml.org/dtds/partwise.dtd">')
    o.append('<score-partwise version="4.0">')
    o.append(f'<work><work-title>{title}</work-title></work>')
    o.append('<identification><creator type="composer">J. J. Fux (ed. Alfred Mann)</creator></identification>')
    o.append('<credit page="1"><credit-type>title</credit-type><credit-words default-x="600" default-y="1600" '
             f'justify="center" valign="top" font-size="22">{title}</credit-words></credit>')
    o.append('<credit page="1"><credit-type>subtitle</credit-type><credit-words default-x="600" default-y="1540" '
             f'justify="center" valign="top" font-size="14">{escape(chapter(fig)[3])} (p. {fig["page"]})</credit-words></credit>')
    o.append('<part-list>')
    if len(fig['staves']) > 1:
        o.append('<part-group number="1" type="start"><group-symbol>bracket</group-symbol>'
                 '<group-barline>no</group-barline></part-group>')
    for i, s in enumerate(fig['staves'], 1):
        name = s['name'] or f'Voice {i}'
        hide = '' if s['name'] else ' print-object="no"'
        o.append(f'<score-part id="P{i}"><part-name{hide}>{name}</part-name>'
                 f'<score-instrument id="P{i}-I1"><instrument-name>{name}</instrument-name>'
                 '<instrument-sound>keyboard.organ.pipe</instrument-sound></score-instrument>'
                 f'<midi-instrument id="P{i}-I1"><midi-channel>{i}</midi-channel><midi-program>20</midi-program>'
                 '</midi-instrument></score-part>')
    if len(fig['staves']) > 1:
        o.append('<part-group number="1" type="stop"/>')
    o.append('</part-list>')
    for i, s in enumerate(fig['staves'], 1):
        o.append(f'<part id="P{i}">')
        tied = [False] * len(s['voices'])
        nbars = len(s['voices'][0])
        for b in range(nbars):
            size = sum(n['len'] for n in s['voices'][0][b])
            o.append(f'<measure number="{b + 1}">')
            if b == 0:
                sign, line, octave = CLEF[s['clef']]
                o.append('<attributes><divisions>2</divisions><key><fifths>0</fifths></key>')
                o.append({'cut': '<time symbol="cut"><beats>2</beats><beat-type>2</beat-type></time>',
                          '3/2': '<time><beats>3</beats><beat-type>2</beat-type></time>',
                          'free': '<time print-object="no"><beats>2</beats><beat-type>2</beat-type></time>'}[fig['meter']])
                o.append(f'<clef><sign>{sign}</sign><line>{line}</line>'
                         + (f'<clef-octave-change>{octave}</clef-octave-change>' if octave else '') + '</clef></attributes>')
                if i == 1:
                    o.append(f'<direction placement="above"><direction-type><words/></direction-type>'
                             f'<sound tempo="{2 * HALF_NOTES_PER_MINUTE}"/></direction>')
            if (i, b + 1) in fig['texts']:
                o.append('<direction placement="above"><direction-type><words>'
                         + escape(fig['texts'][i, b + 1]) + '</words></direction-type></direction>')
            for v, bars in enumerate(s['voices']):
                if v:
                    o.append(f'<backup><duration>{size}</duration></backup>')
                for n in bars[b]:
                    hide = ' print-object="no"' if n['kind'] == 's' else ''
                    tail = (f'<voice>{v + 1}</voice><type>{TYPE[n["type"]]}</type>' + ('<dot/>' if n['dot'] else ''))
                    if n['kind'] != 'n':
                        o.append(f'<note{hide}><rest/><duration>{n["len"]}</duration>{tail}</note>')
                        tied[v] = False
                        continue
                    for k, (step, acc, octv, editor) in enumerate(n['pitches']):
                        alter = {'': '', '#': '<alter>1</alter>', 'b': '<alter>-1</alter>'}[acc]
                        ties = (['stop'] if tied[v] else []) + (['start'] if n['tie'] else [])
                        o.append('<note>' + ('<chord/>' if k else '')
                                 + f'<pitch><step>{step.upper()}</step>{alter}<octave>{octv}</octave></pitch>'
                                 + f'<duration>{n["len"]}</duration>' + ''.join(f'<tie type="{t}"/>' for t in ties) + tail
                                 + (f'<accidental parentheses="yes">{"flat" if acc == "b" else "sharp"}</accidental>' if editor else '')
                                 + (f'<stem>{"down" if v % 2 else "up"}</stem>' if len(s['voices']) > 1 and n['type'] in 'hqe' else '')
                                 + ('<notations>' + ''.join(f'<tied type="{t}"/>' for t in ties) + '</notations>' if ties else '')
                                 + '</note>')
                    tied[v] = n['tie']
            style = 'light-heavy' if b == nbars - 1 else 'light-light' if b + 1 in fig['double'] else ''
            if style:
                o.append(f'<barline location="right"><bar-style>{style}</bar-style></barline>')
            o.append('</measure>')
        o.append('</part>')
    o.append('</score-partwise>')
    return '\n'.join(o)


def main():
    args = sys.argv[1:]
    figs = parse(os.path.join(HERE, 'fux.txt'))
    todo = [f for f in figs if f['meter'] != 'missing']
    bad = [(f['id'], e) for f in todo for e in check(f)]
    for i, e in bad:
        print(f'[{i}] {e}')
    print(f'{len(todo)} examples in the source, {len(bad)} problems, '
          f'missing: {", ".join(f["id"] for f in figs if f["meter"] == "missing") or "none"}', flush=True)
    if bad:
        sys.exit(1)
    if '--check' in args:
        return
    if args:
        todo = [f for f in todo if f['id'] in args]
    with tempfile.TemporaryDirectory() as tmp:
        jobs = []
        for f in todo:
            folder = os.path.join(OUT, chapter(f)[2])
            os.makedirs(folder, exist_ok=True)
            name = names(f)[0]
            xml = os.path.join(tmp, name + '.musicxml')
            open(xml, 'w', encoding='utf-8').write(musicxml(f))
            jobs.append({'in': xml, 'out': os.path.join(folder, name + '.mscz')})
        for k in range(0, len(jobs), 25):
            part = jobs[k:k + 25]
            job = os.path.join(tmp, 'job.json')
            json.dump(part, open(job, 'w'))
            r = subprocess.run([MSCORE, '-j', job], capture_output=True, text=True)
            lost = [j['out'] for j in part if not os.path.exists(j['out'])]
            if r.returncode or lost:
                sys.exit(f'MuseScore failed ({r.returncode}); not made: {lost}\n{r.stderr[-2000:]}')
            print(f'{k + len(part)} of {len(jobs)} files made', flush=True)


if __name__ == '__main__':
    main()
