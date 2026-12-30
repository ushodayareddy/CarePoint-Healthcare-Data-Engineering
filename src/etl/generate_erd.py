"""CarePoint Healthcare Data Engineering | Mission C | Ushodaya Namala."""
from contextlib import closing
from html import escape
from json import dumps
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from config.database import get_connection

AUDIT = ['etl_run_control', 'etl_watermark', 'data_quality_results',
         'quarantine_records', 'recovery_log', 'publication_status']
MASTER = {'patient', 'doctor', 'department', 'patient_cross_reference'}
COLORS = {'Master': '#2455AD', 'Clinical': '#096775',
          'Financial': '#087453', 'ETL and quality': '#7042AE'}


def category(name):
    if name in AUDIT:
        return 'ETL and quality'
    if name in MASTER:
        return 'Master'
    return 'Financial' if name in {'bill', 'payment'} else 'Clinical'


def read_schema():
    with closing(get_connection()) as conn, closing(conn.cursor()) as cur:
        cur.execute("""
            SELECT TABLE_NAME, COLUMN_NAME, COLUMN_TYPE, COLUMN_KEY
            FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE()
            ORDER BY TABLE_NAME, ORDINAL_POSITION
        """)
        tables = {}
        for name, col, dtype, key in cur.fetchall():
            tables.setdefault(name, []).append((col, dtype, key))
        cur.execute("""
            SELECT TABLE_NAME, COLUMN_NAME, REFERENCED_TABLE_NAME,
                   REFERENCED_COLUMN_NAME, CONSTRAINT_NAME
            FROM information_schema.KEY_COLUMN_USAGE
            WHERE TABLE_SCHEMA = DATABASE() AND REFERENCED_TABLE_NAME IS NOT NULL
            ORDER BY TABLE_NAME, CONSTRAINT_NAME, ORDINAL_POSITION
        """)
        return tables, cur.fetchall()


def make_dot(tables, links):
    fk = {(t, c) for t, c, *_ in links}
    ports = {(t, c): f'p{i}' for t, cols in tables.items()
             for i, (c, _, _) in enumerate(cols)}
    legend = ''.join(f'<TD BGCOLOR="{color}"><FONT COLOR="white">{name}</FONT></TD>'
                     for name, color in COLORS.items())
    lines = ['digraph CarePoint {',
             'graph [rankdir=LR, bgcolor=white, pad=0.25, nodesep=0.32, ranksep=0.88,'
             ' splines=spline, pack=28, packmode="array_u1", labelloc=t, fontname="Helvetica",'
             ' label=<<TABLE BORDER="0" CELLBORDER="0" CELLPADDING="6">'
             '<TR><TD COLSPAN="4"><FONT POINT-SIZE="26" COLOR="#132F4D"><B>'
             'CarePoint Healthcare Data Warehouse</B></FONT></TD></TR>'
             f'<TR>{legend}</TR><TR><TD COLSPAN="4">Entity relationship diagram   |   '
             'PK = primary key    FK = foreign key    UQ = unique    |    Parent &#8594; child'
             '</TD></TR></TABLE>>];',
             'node [shape=plain, fontname="Helvetica", fontcolor="#162D46"];',
             'edge [color="#536E89", penwidth=1.5, arrowsize=0.75];']
    audit = [t for t in AUDIT if t in tables]
    for order, group in enumerate(([t for t in tables if t not in audit], audit)):
        if not group:
            continue
        lines.append(f'subgraph cluster_{order} {{ graph [sortv={order+1}, label="", color="transparent"];')
        for t in group:
            color = COLORS[category(t)]
            rows = [f'<TR><TD COLSPAN="3" BGCOLOR="{color}"><FONT COLOR="white" POINT-SIZE="15">'
                    f'<B>{escape(t.upper())}</B></FONT></TD></TR>']
            for i, (c, dtype, key) in enumerate(tables[t]):
                marks = [m for m, show in [('PK', key == 'PRI'), ('FK', (t, c) in fk),
                                           ('UQ', key == 'UNI')] if show]
                marker = '/'.join(marks) or '&#160;'
                dtype = 'ENUM' if dtype.lower().startswith('enum(') else escape(dtype)
                bg = '#EDF3F9' if i % 2 == 0 else '#FFFFFF'
                p = ports[t, c]
                rows.append(f'<TR><TD PORT="{p}w" BGCOLOR="{bg}"><FONT POINT-SIZE="11" COLOR="#994300">'
                            f'<B>{marker}</B></FONT></TD><TD ALIGN="LEFT" BGCOLOR="{bg}">'
                            f'<FONT POINT-SIZE="13">{escape(c)}</FONT></TD>'
                            f'<TD PORT="{p}e" ALIGN="LEFT" BGCOLOR="{bg}">'
                            f'<FONT POINT-SIZE="11" COLOR="#43566D">{dtype}</FONT></TD></TR>')
            lines.append(f'{dumps(t)} [label=<<TABLE BORDER="1" COLOR="#BED0E0" CELLBORDER="0" '
                         'CELLSPACING="0" CELLPADDING="4">' + ''.join(rows) + '</TABLE>>];')
        if order and len(group) > 1:
            # Layout guides only. Never draw additional database relationships.
            lines.append(' -> '.join(map(dumps, group[:3])) + ' [style=invis, weight=100];')
            if len(group) > 3:
                lines.append(" -> ".join(map(dumps, group[3:])) + " [style=invis, weight=100];")
                lines.append("{rank=same; " + dumps(group[0]) + "; " + dumps(group[3]) + ";}")
        lines.append('}')
    for child, col, parent, ref, _ in links:
        lines.append(f'{dumps(parent)}:{ports[parent, ref]}e:e -> '
                     f'{dumps(child)}:{ports[child, col]}w:w;')
    return '\n'.join(lines + ['}'])


def generate_erd():
    tables, links = read_schema()
    if not tables:
        raise ValueError('No tables found in the selected database')
    source = make_dot(tables, links)
    docs = Path('docs')
    docs.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=docs) as tmp:
        outputs = []
        for fmt, dpi, signature in [('png', 150, b'\x89PNG'), ('pdf', 72, b'%PDF')]:
            path = Path(tmp) / f'ER_Diagram.{fmt}'
            result = subprocess.run(['dot', f'-Gdpi={dpi}', f'-T{fmt}', '-o', str(path)],
                                    input=source, text=True, capture_output=True)
            if result.stderr:
                print(result.stderr.strip())
            result.check_returncode()
            with path.open('rb') as stream:
                if stream.read(4) != signature:
                    raise ValueError(f'Invalid {fmt} export')
            outputs.append(path)
        for path in outputs:
            path.replace(docs / path.name)
    print('CAREPOINT HEALTHCARE DATA ENGINEERING\nMISSION C - ER DIAGRAM GENERATION')
    print('Total Tables          :', len(tables))
    print('Foreign Keys          :', len({(r[0], r[4]) for r in links}))
    print('Column Relationships  :', len(links))
    for fmt in ('png', 'pdf'):
        print(f'{fmt.upper()} Export            : SUCCESS  docs/ER_Diagram.{fmt}')
    print('ER DIAGRAM GENERATED SUCCESSFULLY')


if __name__ == '__main__':
    generate_erd()
