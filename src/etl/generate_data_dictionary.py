"""CarePoint Mission C | Ushodaya Namala. Run from the repository root."""
from contextlib import closing
from pathlib import Path
from collections import defaultdict
from textwrap import wrap
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

GRAIN = dict(zip(
    'department doctor patient patient_cross_reference appointment visit lab_order prescription pharmacy_dispensing admission bill payment etl_run_control etl_watermark quarantine_records data_quality_results recovery_log publication_status'.split(),
    ['department', 'doctor', 'canonical patient', 'source patient mapped to a canonical identity',
     'scheduled appointment per source', 'visit per source', 'laboratory order per source',
     'prescription per source, with one medicine code', 'dispensing event per source',
     'inpatient admission per source', 'bill per source', 'payment event per source',
     'source execution within a run', 'current checkpoint per source', 'quarantined record occurrence',
     'quality summary per run and source', 'recovery attempt', 'publication decision per run and dataset']))
NOTES = dict(dob='Patient date of birth', name_token='Token representing the patient name',
    phone_token='Token representing the patient phone number', doctor_name_token='Token representing the doctor name',
    canonical_patient_id='Business identifier shared across matched patient identities',
    source_patient_id='Patient identifier within the originating system',
    source_system='Originating system for this row', source_name='Input dataset tracked by the pipeline',
    batch_id='Batch associated with this row', run_id='Pipeline execution identifier',
    created_at='Time the warehouse row was created', updated_at='Last warehouse row update',
    source_updated_at='Last change in the source, used for incremental extraction',
    last_watermark='Progress boundary saved for the next extraction', active_flag='Whether the record is active',
    quality_score='Data quality score from 0 to 100', confidence_score='Confidence in the patient match',
    original_record='Source payload retained for review', amount='Amount of this payment',
    net_amount='Final bill amount after discounts', medicine_code='Medicine identifier linking dispensing to the prescribed item',
    transaction_reference='Payment reference within the source system', last_source_sequence='Source sequence at the saved checkpoint',
    blocking_reason='Reason publication was withheld', rows_before='Row count before recovery', rows_after='Row count after recovery')


def read_live():
    from config.database import get_connection
    with closing(get_connection()) as db, closing(db.cursor()) as cur:
        def query(fields, table, condition, order):
            cur.execute(f"SELECT {fields} FROM information_schema.{table} WHERE TABLE_SCHEMA=DATABASE() {condition} ORDER BY {order}")
            return cur.fetchall()
        columns = query('TABLE_NAME,COLUMN_NAME,COLUMN_TYPE,IS_NULLABLE,COLUMN_DEFAULT,EXTRA',
                        'COLUMNS','','TABLE_NAME,ORDINAL_POSITION')
        indexes = query('TABLE_NAME,INDEX_NAME,NON_UNIQUE,COLUMN_NAME','STATISTICS','','TABLE_NAME,INDEX_NAME,SEQ_IN_INDEX')
        links = query('TABLE_NAME,CONSTRAINT_NAME,COLUMN_NAME,REFERENCED_TABLE_NAME,REFERENCED_COLUMN_NAME',
                      'KEY_COLUMN_USAGE','AND REFERENCED_TABLE_NAME IS NOT NULL','TABLE_NAME,CONSTRAINT_NAME,ORDINAL_POSITION')
        return columns, indexes, links


def describe(t,c,roles):
    if 'PK' in roles:
        return 'Warehouse key for this ' + t.replace('_',' ') + ' row'
    if c in NOTES:
        return NOTES[c]
    if c.endswith('_key'):
        return 'Links to the related ' + c[:-4].replace('_',' ') + ' row'
    if c.endswith('_id'):
        return 'Identifier for the ' + c[:-3].replace('_',' ')
    if c.startswith('rows_'):
        return 'Number of rows ' + c[5:] + ' during this execution'
    return c.replace('_',' ').capitalize() + ' for this ' + t.replace('_',' ') + ' record'


def generate(columns,indexes,links,source='MySQL information_schema'):
    names = list(dict.fromkeys(r[0] for r in columns))
    if set(names) != set(GRAIN):
        raise ValueError(f'Check schema or update GRAIN for {set(names)^set(GRAIN)}')
    roles, groups, refs = defaultdict(list), defaultdict(list), defaultdict(list)
    for t,n,ordinary,c in indexes:
        kind = 'PK' if n=='PRIMARY' else 'IX' if ordinary else 'UQ'
        groups[t,n,kind].append(c)
        roles[t,c].append(kind)
    for t,n,c,parent,pc in links:
        roles[t,c].append('FK')
        refs[t,n,parent].append((c,pc))
    ix = [[t,n,k,', '.join(cs)] for (t,n,k),cs in groups.items()]
    fk = [[t,n,', '.join(a for a,b in pairs),p,', '.join(b for a,b in pairs)]
          for (t,n,p),pairs in refs.items()]
    fields = []
    for t,c,d,nullable,default,extra in columns:
        tags = list(dict.fromkeys(roles[t,c]))
        fields.append([t,c,describe(t,c,tags),d,nullable,'—' if default is None else str(default),', '.join(tags),extra])
    grain = [[t,'One '+GRAIN[t],sum(r[0]==t for r in fields),
              ' / '.join(r[3] for r in ix if r[0]==t and r[2]=='UQ') or 'PK only',
              ', '.join(dict.fromkeys(r[3] for r in fk if r[0]==t)) or 'None declared'] for t in names]
    sections = [
        ('Tables',['Table','One row represents','Columns','Unique sets','Parent tables'],grain,[30,48,12,45,38]),
        ('Columns',['Table','Column','Business meaning','SQL type','Nullable','Default','Keys','Extra'],fields,[28,28,48,36,13,25,16,30]),
        ('Relationships',['Child','Constraint','Child columns','Parent','Parent columns'],fk,[28,39,36,27,36]),
        ('Indexes',['Table','Index','Kind','Ordered columns'],ix,[29,44,12,48])]
    docs = Path('docs')
    docs.mkdir(exist_ok=True)
    note = f'{source} • PK primary, UQ unique, FK foreign, IX ordinary index. Keys can span columns. A dash means no reported default.'
    wb = Workbook()
    wb.remove(wb.active)
    md = {}
    for title,head,rows,widths in sections:
        ws = wb.create_sheet(title)
        end = get_column_letter(len(head))
        ws.append([f'CarePoint   /   {title}     •     {len(rows)} entries'])
        ws.append([note])
        for i in (1,2):
            ws.merge_cells(f'A{i}:{end}{i}')
        ws.append(head)
        for row in rows:
            ws.append(row)
        for j,w in enumerate(widths,1):
            ws.column_dimensions[get_column_letter(j)].width=w
        for i,row in enumerate(ws.rows,1):
            color = {1:'16324F',2:'E1EEF6',3:'086A70'}.get(i,'EFF5FA' if i%2 else 'FFFFFF')
            for cell in row:
                cell.fill=PatternFill('solid',fgColor=color)
                cell.font=Font(name='Calibri',size=15 if i==1 else 11,bold=i in (1,3),color='FFFFFF' if i in (1,3) else '19344D')
                cell.alignment=Alignment(vertical='center',wrap_text=True)
            ws.row_dimensions[i].height=36 if i<=3 else 9+17*max(1,max(len(wrap(str(c.value),int(w*.8))) for c,w in zip(row,widths)))
        ws.freeze_panes='B4'
        ws.auto_filter.ref=f'A3:{end}{ws.max_row}'
        ws.sheet_view.showGridLines=False
        def line(values):
            return '| '+' | '.join(str(v).replace('|',r'\|') for v in values)+' |'
        md[title]='## '+title+'\n\n'+'\n'.join(map(line,[head,['---']*len(head)]+rows))
    path=docs/'Data_Dictionary.xlsx'
    wb.save(path)
    check=load_workbook(path,read_only=True)
    for title,_,rows,_ in sections:
        if check[title].max_row!=len(rows)+3:
            raise ValueError(title)
    check.close()
    (docs/'Data_Dictionary.md').write_text('# CarePoint data dictionary\n\n'+note+'\n\n'+'\n\n'.join(md.values())+'\n',encoding='utf8')
    (docs/'Table_Grain_and_Relationships.md').write_text('# CarePoint table grain and relationships\n\n'+source+
        '\n\nEach unique set is listed separately. Each foreign key points from a child to a parent. Multiple child rows can reference the same parent unless uniqueness restricts them.\n\n'
        'A dispensing event must match both the prescription key and medicine code on the same prescription. Control tables use operational identifiers such as run_id and batch_id without declared foreign keys.\n\n'+md['Tables']+'\n\n'+md['Relationships']+'\n',encoding='utf8')
    print('CarePoint | Mission C |',source)
    print(f'{len(names)} tables | {len(fields)} columns | {len(fk)} foreign keys | {len(links)} column links')
    print(f'{len(ix)} indexes including primary and unique keys')
    print('Workbook reopened and row counts verified. Three documentation files written to docs/.')


if __name__=='__main__':
    generate(*read_live())
