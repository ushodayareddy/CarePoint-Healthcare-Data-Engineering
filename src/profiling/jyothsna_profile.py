"""Mission A: Pandas profiling of immutable source files."""
import pandas as pd
from src.quality.jyothsna_contract import RAW,FIELDS,KEY,GLOBAL,file_sha,write_rows

def profile(folder,batch):
    summary=[]; columns=[]
    for t in RAW:
        path=folder/(t+'.csv')
        raw=pd.read_csv(path,dtype=str,keep_default_na=False,encoding='utf-8-sig')
        inferred=pd.read_csv(path,encoding='utf-8-sig',low_memory=False)
        norm=raw.apply(lambda x:x.str.strip())
        keys=[KEY[t]] if t in GLOBAL else ['source_system',KEY[t]]
        # Empty keys and namespaces are not business keys.
        valid=norm[keys].ne('').all(axis=1)
        summary.append(dict(batch_id=batch,source_name=path.name,total_rows=len(raw),
            column_count=len(raw.columns),columns='|'.join(raw.columns),null_cells=int(norm.eq('').sum().sum()),
            null_pct=round(100*norm.eq('').sum().sum()/max(1,raw.size),4),
            exact_duplicate_rows=int(raw.duplicated().sum()),duplicate_business_keys=int(norm.loc[valid,keys].duplicated().sum()),
            distinct_business_keys=int(len(norm.loc[valid,keys].drop_duplicates())),sha256=file_sha(path)))
        for c in raw:
            missing=int(norm[c].eq('').sum())
            columns.append(dict(batch_id=batch,source_name=path.name,column=c,inferred_dtype=str(inferred[c].dtype),
                null_count=missing,null_pct=round(100*missing/max(1,len(raw)),4),distinct_nonblank=int(norm.loc[norm[c].ne(''),c].nunique())))
    return summary,columns

def save_profiles(out,summary,columns):
    write_rows(out/'source_profile.csv',list(summary[0]),summary)
    write_rows(out/'column_profile.csv',list(columns[0]),columns)
