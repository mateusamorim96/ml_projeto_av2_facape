"""Gera tabelas agregadas da E2; nao exporta linhas de pacientes."""
from pathlib import Path
from collections import Counter
import argparse,csv,json
DESCRIPTIONS={
"TP_NOT":"Tipo de notificacao","ID_AGRAVO":"Agravo notificado (CID-10)","DT_NOTIFIC":"Data de notificacao",
"SEM_NOT":"Semana epidemiologica da notificacao","NU_ANO":"Ano da notificacao","SG_UF_NOT":"UF notificadora",
"ID_MUNICIP":"Municipio notificador","ID_REGIONA":"Regional notificadora","ID_UNIDADE":"Unidade notificadora",
"DT_SIN_PRI":"Data de primeiros sintomas","SEM_PRI":"Semana epidemiologica de primeiros sintomas",
"ANO_NASC":"Ano de nascimento","DT_NASC":"Data de nascimento","NU_IDADE_N":"Idade codificada com unidade",
"CS_SEXO":"Sexo registrado","CS_GESTANT":"Situacao gestacional","CS_RACA":"Raca/cor declarada",
"CS_ESCOL_N":"Escolaridade","SG_UF":"UF de residencia","ID_MN_RESI":"Municipio de residencia",
"ID_RG_RESI":"Regional de residencia","ID_PAIS":"Pais de residencia","DT_INVEST":"Data da investigacao",
"ID_OCUPA_N":"Ocupacao","FEBRE":"Febre","MIALGIA":"Mialgia","CEFALEIA":"Cefaleia",
"EXANTEMA":"Exantema","VOMITO":"Vomito","NAUSEA":"Nausea","DOR_COSTAS":"Dor nas costas",
"CONJUNTVIT":"Conjuntivite","ARTRITE":"Artrite","ARTRALGIA":"Artralgia","PETEQUIA_N":"Petequias",
"LEUCOPENIA":"Leucopenia","LACO":"Prova do laco","DOR_RETRO":"Dor retro-orbitaria",
"DIABETES":"Diabetes","HEMATOLOG":"Doenca hematologica","HEPATOPAT":"Hepatopatia",
"RENAL":"Doenca renal","HIPERTENSA":"Hipertensao arterial","ACIDO_PEPT":"Doenca acido-peptica",
"AUTO_IMUNE":"Doenca autoimune","DT_CHIK_S1":"Data da primeira coleta para chikungunya",
"DT_CHIK_S2":"Data da segunda coleta para chikungunya","DT_PRNT":"Data de coleta PRNT",
"RES_CHIKS1":"Resultado primeira amostra chikungunya","RES_CHIKS2":"Resultado segunda amostra chikungunya",
"RESUL_PRNT":"Resultado PRNT","DT_SORO":"Data de coleta sorologia","RESUL_SORO":"Resultado sorologia",
"DT_NS1":"Data de coleta NS1","RESUL_NS1":"Resultado NS1","DT_VIRAL":"Data de coleta isolamento viral",
"RESUL_VI_N":"Resultado isolamento viral","DT_PCR":"Data de coleta RT-PCR","RESUL_PCR_":"Resultado RT-PCR",
"SOROTIPO":"Sorotipo","HISTOPA_N":"Resultado histopatologia","IMUNOH_N":"Resultado imunohistoquimica",
"HOSPITALIZ":"Ocorreu hospitalizacao","DT_INTERNA":"Data de internacao","UF":"UF de hospitalizacao",
"MUNICIPIO":"Municipio de hospitalizacao","TPAUTOCTO":"Caso autoctone de residencia","COUFINF":"UF provavel de infeccao",
"COPAISINF":"Pais provavel de infeccao","COMUNINF":"Municipio provavel de infeccao",
"CLASSI_FIN":"Classificacao final","CRITERIO":"Criterio de confirmacao/descarte","DOENCA_TRA":"Doenca relacionada ao trabalho",
"CLINC_CHIK":"Apresentacao clinica chikungunya","EVOLUCAO":"Evolucao do caso","DT_OBITO":"Data de obito",
"DT_ENCERRA":"Data de encerramento","ALRM_HIPOT":"Alarme: hipotensao postural/lipotimia",
"ALRM_PLAQ":"Alarme: queda de plaquetas","ALRM_VOM":"Alarme: vomitos persistentes",
"ALRM_SANG":"Alarme: sangramento de mucosa","ALRM_HEMAT":"Alarme: aumento de hematocrito",
"ALRM_ABDOM":"Alarme: dor abdominal","ALRM_LETAR":"Alarme: letargia/irritabilidade",
"ALRM_HEPAT":"Alarme: hepatomegalia","ALRM_LIQ":"Alarme: acumulo de liquidos","DT_ALRM":"Data de sinais de alarme",
"GRAV_PULSO":"Gravidade: pulso debil/indetectavel","GRAV_CONV":"Gravidade: pressao convergente",
"GRAV_ENCH":"Gravidade: enchimento capilar lento","GRAV_INSUF":"Gravidade: insuficiencia respiratoria",
"GRAV_TAQUI":"Gravidade: taquicardia","GRAV_EXTRE":"Gravidade: extremidades frias",
"GRAV_HIPOT":"Gravidade: hipotensao tardia","GRAV_HEMAT":"Gravidade: hematemese","GRAV_MELEN":"Gravidade: melena",
"GRAV_METRO":"Gravidade: metrorragia","GRAV_SANG":"Gravidade: sangramento do sistema nervoso central",
"GRAV_AST":"Gravidade: AST/ALT elevada","GRAV_MIOC":"Gravidade: miocardite","GRAV_CONSC":"Gravidade: alteracao da consciencia",
"GRAV_ORGAO":"Gravidade: comprometimento de outros orgaos","DT_GRAV":"Data de sinais de gravidade",
"MANI_HEMOR":"Manifestacoes hemorragicas (legado)","EPISTAXE":"Epistaxe (legado)",
"GENGIVO":"Gengivorragia (legado)","METRO":"Metrorragia (legado)","PETEQUIAS":"Petequias (legado)",
"HEMATURA":"Hematuria (legado)","SANGRAM":"Sangramento gastrointestinal (legado)",
"LACO_N":"Prova do laco (legado)","PLASMATICO":"Extravasamento plasmatico (legado)",
"EVIDENCIA":"Evidencia de extravasamento (legado)","PLAQ_MENOR":"Plaquetometria (legado)",
"CON_FHD":"Classificacao de febre hemorragica (legado)","COMPLICA":"Complicacoes (legado)",
"TP_SISTEMA":"Sistema de origem","NDUPLIC_N":"Marcacao de duplicidade pela fonte",
"DT_DIGITA":"Data de digitacao","CS_FLXRET":"Controle de fluxo de retorno",
"FLXRECEBI":"Controle de recebimento de fluxo","MIGRADO_W":"Migracao de sistema legado"}
CLINICAL=set("FEBRE MIALGIA CEFALEIA EXANTEMA VOMITO NAUSEA DOR_COSTAS CONJUNTVIT ARTRITE ARTRALGIA PETEQUIA_N LEUCOPENIA LACO DOR_RETRO DIABETES HEMATOLOG HEPATOPAT RENAL HIPERTENSA ACIDO_PEPT AUTO_IMUNE".split())
MODEL=set("NU_IDADE_N CS_SEXO CS_GESTANT DT_NOTIFIC DT_SIN_PRI".split())
AUDIT=set("CS_RACA CS_ESCOL_N ID_MN_RESI ID_RG_RESI".split())
def role(c):
    if c=="HOSPITALIZ":return "alvo","somente rotulo, nunca atributo"
    if c in MODEL:return "fonte_de_atributo","dados gerais ou calendario; preparar apenas no treino"
    if c in AUDIT:return "auditoria_subgrupo","fora de X principal; uso agregado para equidade"
    if c in {"SG_UF","TP_NOT","ID_AGRAVO","NDUPLIC_N"}:return "filtro","populacao elegivel; fora de X"
    if c in {"DT_INTERNA","DT_ENCERRA"}:return "auditoria_desfecho","datas posteriores; fora de X"
    if c in CLINICAL:return "excluida","sem historico de preenchimento que comprove disponibilidade inicial"
    if c in {"DT_NASC","ANO_NASC"}:return "excluida","quase identificador; usar idade agregada"
    return "excluida","informacao posterior, identificador de servico, administrativa ou redundante"
def datatype(c):
    if c.startswith("DT_"):return "data ISO","dia"
    if c=="NU_IDADE_N":return "codigo inteiro composto","hora/dia/mes/ano conforme primeiro digito"
    if c=="PLAQ_MENOR":return "codigo/medida legada","consultar dicionario; excluida"
    return "categoria/codigo textual","sem unidade fisica"
def write_csv(path,rows):
    with path.open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--report",type=Path,required=True);ap.add_argument("--output-dir",type=Path,required=True)
    args=ap.parse_args();args.output_dir.mkdir(parents=True,exist_ok=True)
    d=json.loads(args.report.read_text(encoding="utf-8"));rows=[];flow=[];summary=[]
    for r in d["results"]:
        year=2000+int(r["file"][6:8])
        summary.append({"year":year,"national_rows":r["national_rows"],"pe_rows":r["residence_pe_rows"],"columns":len(r["columns"]),"hospitalized_registered":r["hospitalization"].get("1",0),"eligible":r["eligible"]["n"],"positive":r["eligible"]["positive"],"negative":r["eligible"]["negative"],"prevalence_percent":100*r["eligible"]["prevalence"]})
        for reason,n in r["cohort_flow"].items():flow.append({"year":year,"reason_exclusive":reason,"n":n})
        for scope,key in [("pe","pe_fields"),("eligible","eligible_fields")]:
            for c,v in r[key].items():
                if c not in DESCRIPTIONS:raise ValueError("Campo sem documentacao: "+c)
                use,reason=role(c);typ,unit=datatype(c)
                rows.append({"year":year,"scope":scope,"column":c,"description":DESCRIPTIONS[c],"type":typ,"unit":unit,"min":v.get("numeric_min",v.get("min","")),"max":v.get("numeric_max",v.get("max","")),"blank_n":v["blank"],"blank_percent":v["blank_percent"],"ignored_n":v["ignored"],"distinct_nonblank":v["distinct_nonblank"],"role":use,"reason":reason,"origin":r["file"]})
    write_csv(args.output_dir/"dicionario-variaveis.csv",rows)
    write_csv(args.output_dir/"fluxo-coorte.csv",flow)
    write_csv(args.output_dir/"resumo-dados.csv",summary)
    print("OK: tabelas agregadas geradas; nenhum microdado exportado")
if __name__=="__main__":main()
