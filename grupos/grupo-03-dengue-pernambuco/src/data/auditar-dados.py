"""Auditoria E2: leitura em fluxo de CSVs oficiais, sem exportar microdados."""
from pathlib import Path
from collections import Counter
from datetime import date,datetime,timezone
from functools import lru_cache
import argparse,csv,hashlib,io,json,zipfile

@lru_cache(maxsize=50000)
def parse_date(value):
    if not value:return None
    try:
        return date.fromisoformat(value[:10]) if "-" in value[:10] else datetime.strptime(value,"%d/%m/%Y").date()
    except ValueError:return None

def code(value):
    value=value.strip()
    return value[:-2] if value.endswith(".0") else value

def cohort_reason(r):
    if r["ID_AGRAVO"] not in ("A90","A91"):return "agravo_diferente"
    if r["TP_NOT"]!="2":return "notificacao_nao_individual"
    if r.get("NDUPLIC_N")=="2":return "duplicidade_marcada_pela_fonte"
    if r["HOSPITALIZ"] not in ("1","2"):return "alvo_ausente_ignorado_invalido"
    dn=parse_date(r["DT_NOTIFIC"]);ds=parse_date(r["DT_SIN_PRI"])
    if dn is None:return "notificacao_invalida"
    if ds is None or ds>dn:return "sintomas_ausentes_ou_posteriores"
    de=parse_date(r["DT_ENCERRA"])
    if de is None or de<dn:return "encerramento_ausente_ou_anterior"
    di=parse_date(r["DT_INTERNA"])
    if r["HOSPITALIZ"]=="2":
        if r["DT_INTERNA"]:return "nao_internado_com_data_internacao"
        return "elegivel_negativo"
    if di is None:return "internacao_sem_data_valida"
    if di<dn:return "internacao_antes_notificacao"
    if di==dn:return "internacao_mesmo_dia"
    if di>de:return "internacao_apos_encerramento"
    return "elegivel_positivo"

def inspect(path):
    national=0;pe=0;malformed=0; cols={}; cohort_cols={}
    quality=Counter();hospital=Counter();reasons=Counter();agravos=Counter()
    fingerprints=set();duplicates=0;eligible_fingerprints=set();eligible_duplicates=0
    co=Counter();lag=Counter();notification_years=Counter();flags=Counter();age_invalid=0;age_years=[];cohort_age_years=[];total_age_years=[];profile_labels={};eligible_age_invalid=0
    def age(v):
        if not v.isdigit() or len(v)!=4 or v[0] not in "1234":return None
        unit=int(v[0]);amount=int(v[1:]);value=amount/{1:8766,2:365.25,3:12,4:1}[unit]
        return value if 0<=value<=130 else None
    with zipfile.ZipFile(path) as z:
        members=[n for n in z.namelist() if n.lower().endswith(".csv")]
        if len(members)!=1:raise ValueError("Esperado um CSV por ZIP")
        info=z.getinfo(members[0])
        with z.open(info) as f:
            sample=f.read(8192)
        encoding="utf-8-sig"
        sample.decode(encoding)
        delimiter=";" if sample.splitlines()[0].count(b";")>sample.splitlines()[0].count(b",") else ","
        with z.open(info) as b:
            reader=csv.reader(io.TextIOWrapper(b,encoding=encoding,newline=""),delimiter=delimiter)
            header=next(reader);header=[c.strip().upper() for c in header]
            if len(header)!=len(set(header)):raise ValueError("Colunas duplicadas")
            idx=header.index("SG_UF")
            cols={c:Counter() for c in header};cohort_cols={c:Counter() for c in header}
            for row in reader:
                national+=1
                if len(row)!=len(header):malformed+=1;continue
                if code(row[idx])!="26":continue
                pe+=1;r={c:code(v) for c,v in zip(header,row)}
                av=age(r["NU_IDADE_N"])
                if av is None:age_invalid+=1
                else:total_age_years.append(av)
                for c,v in r.items():cols[c][v]+=1
                hospital[r["HOSPITALIZ"] or "BRANCO"]+=1;agravos[r["ID_AGRAVO"]]+=1
                dn=parse_date(r["DT_NOTIFIC"]);di=parse_date(r["DT_INTERNA"])
                de=parse_date(r["DT_ENCERRA"]);ds=parse_date(r["DT_SIN_PRI"])
                notification_years[str(dn.year) if dn else "INVALIDO"]+=1
                for c in ("DT_NOTIFIC","DT_SIN_PRI","DT_INTERNA","DT_ENCERRA"):
                    if r[c] and parse_date(r[c]) is None:quality[c+"_invalida"]+=1
                if dn and ds and ds>dn:quality["sintoma_apos_notificacao"]+=1
                if de and dn and de<dn:quality["encerramento_antes_notificacao"]+=1
                if de and di and de<di:quality["encerramento_antes_internacao"]+=1
                if de and dn and (de-dn).days>60:quality["encerramento_mais_60_dias"]+=1
                if dn and di:lag[str((di-dn).days)]+=1
                digest=hashlib.sha256("\x1f".join(row).encode()).digest()
                if digest in fingerprints:duplicates+=1
                fingerprints.add(digest)
                flags[r.get("NDUPLIC_N","") or "BRANCO"]+=1
                reason=cohort_reason(r);reasons[reason]+=1
                if reason.startswith("elegivel_"):
                    co["positive" if reason.endswith("positivo") else "negative"]+=1
                    if av is not None:cohort_age_years.append(av)
                    else:eligible_age_invalid+=1
                    profile=(r["NU_IDADE_N"],r["CS_SEXO"],r["CS_GESTANT"],str(dn.month),(dn-ds).days)
                    profile_labels.setdefault(profile,set()).add(r["HOSPITALIZ"])
                    if digest in eligible_fingerprints:eligible_duplicates+=1
                    eligible_fingerprints.add(digest)
                    for c,v in r.items():cohort_cols[c][v]+=1
    def summarise(counts,n):
        result={}
        for c,counter in counts.items():
            nonblank=[v for v in counter if v]
            ignored={"I"} if c=="CS_SEXO" else ({"9","09","99"} if c=="CS_ESCOL_N" else ({"9"} if c in ["HOSPITALIZ","CS_RACA","CS_GESTANT"] else set()))
            out={"blank":counter.get("",0),"blank_percent":100*counter.get("",0)/n if n else None,"ignored":sum(counter[x] for x in ignored),"distinct_nonblank":len(nonblank)}
            if nonblank:
                out.update(min=min(nonblank),max=max(nonblank))
                if all(v.isdigit() for v in nonblank):out.update(numeric_min=min(map(int,nonblank)),numeric_max=max(map(int,nonblank)))
            # Valores individuais e codigos geograficos nao sao publicados.
            if c in ["HOSPITALIZ","ID_AGRAVO","CS_SEXO","CS_GESTANT","CS_RACA","CS_ESCOL_N"]:
                out["codes"]=sorted(nonblank)
            result[c]=out
        return result
    n=co["positive"]+co["negative"]
    return {"file":path.name,"national_rows":national,"malformed_rows":malformed,"residence_pe_rows":pe,"columns":header,
        "csv_member":info.filename,"csv_uncompressed_bytes":info.file_size,"encoding":encoding,"delimiter":delimiter,
        "hospitalization":dict(hospital),"agravos":dict(agravos),"notification_years":dict(notification_years),
        "exact_duplicate_excess":duplicates,"eligible_exact_duplicate_excess":eligible_duplicates,
        "age_invalid":age_invalid,"eligible_age_invalid":eligible_age_invalid,"profiles_with_both_labels":sum(len(s)>1 for s in profile_labels.values()),"age_years_range":[min(total_age_years),max(total_age_years)] if total_age_years else None,"eligible_age_years_range":[min(cohort_age_years),max(cohort_age_years)] if cohort_age_years else None,
        "quality":dict(quality),"duplicate_flags":dict(flags),"cohort_flow":dict(reasons),
        "eligible":{"n":n,"positive":co["positive"],"negative":co["negative"],"prevalence":co["positive"]/n if n else None},
        "internation_delay_min":min(map(int,lag)) if lag else None,"internation_delay_max":max(map(int,lag)) if lag else None,
        "pe_fields":summarise(cols,pe),"eligible_fields":summarise(cohort_cols,n)}

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--raw-dir",type=Path,required=True);ap.add_argument("--output-dir",type=Path,required=True)
    ap.add_argument("--years",nargs="+",type=int,default=[2019,2020,2021,2022,2023,2024]);ap.add_argument("--source-config",type=Path)
    args=ap.parse_args();args.output_dir.mkdir(parents=True,exist_ok=True)
    expected={}
    if args.source_config:
        cfg=json.loads(args.source_config.read_text(encoding="utf-8"))
        expected={r["name"]:r["sha256"] for r in cfg["resources"]}
    results=[]
    for full_year in args.years:
        year=full_year%100
        p=args.raw_dir/f"dengbr{year}.csv.zip"
        with p.open("rb") as raw: digest=hashlib.file_digest(raw,"sha256").hexdigest()
        if expected and expected.get(p.name)!=digest:raise ValueError("Hash divergente: "+p.name)
        result=inspect(p);result["sha256"]=digest
        assert sum(result["cohort_flow"].values())==result["residence_pe_rows"]
        assert result["eligible"]["n"]==result["eligible"]["positive"]+result["eligible"]["negative"]
        assert result["malformed_rows"]==0,"Linhas irregulares: auditar antes de continuar"
        results.append(result)
        print(json.dumps({k:result[k] for k in ["file","national_rows","residence_pe_rows","hospitalization","eligible","cohort_flow","exact_duplicate_excess"]}),flush=True)
        (args.output_dir/f"audit-{year}.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    report={"generated_at":datetime.now(timezone.utc).isoformat(),"rules_version":"e2-v2","script_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),"results":results,
        "same_schema":all(x["columns"]==results[0]["columns"] for x in results),
        "common_columns":sorted(set.intersection(*(set(x["columns"]) for x in results))),
        "model_source_columns":["NU_IDADE_N","CS_SEXO","CS_GESTANT","DT_NOTIFIC","DT_SIN_PRI"]}
    assert all(set(report["model_source_columns"]+["HOSPITALIZ","DT_INTERNA","DT_ENCERRA","SG_UF","TP_NOT","ID_AGRAVO"]).issubset(r["columns"]) for r in results)
    assert all(r["eligible"]["positive"]>0 and r["eligible"]["negative"]>0 for r in results)
    (args.output_dir/"audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print("Schemas identicos:",report["same_schema"],flush=True)
if __name__=="__main__":main()
