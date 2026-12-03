"""Aquisição reproduzível dos recursos oficiais usados na E2 (somente stdlib)."""
from pathlib import Path
from datetime import datetime, timezone
import argparse,hashlib,json,time,urllib.request

def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()

def acquire(resource, raw_dir, verify_only=False):
    name=resource["name"]
    if Path(name).name!=name:raise ValueError("Nome de recurso invalido")
    target=raw_dir/name
    if target.exists():
        if sha256(target)!=resource["sha256"]:
            raise ValueError(f"Cache divergente, preservado para investigacao: {name}")
        return {"name":name,"sha256":resource["sha256"],"bytes":target.stat().st_size,"mode":"verified_cache"}
    if verify_only:raise FileNotFoundError(target)
    partial=target.with_suffix(target.suffix+".part")
    for attempt in range(3):
        try:
            with urllib.request.urlopen(resource["url"],timeout=90) as response, partial.open("wb") as out:
                while chunk:=response.read(1024*1024):out.write(chunk)
            if partial.stat().st_size!=resource["bytes"] or sha256(partial)!=resource["sha256"]:
                raise ValueError(f"Provedor pode ter revisado o recurso: {name}; conferir metadados antes de alterar hashes")
            partial.replace(target)
            return {"name":name,"sha256":resource["sha256"],"bytes":target.stat().st_size,"mode":"download"}
        except (OSError,ValueError):
            if attempt==2:raise
            time.sleep(2**attempt)

def main():
    group=Path(__file__).resolve().parents[2]
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config",type=Path,default=group/"configs/dados.json")
    parser.add_argument("--raw-dir",type=Path,default=group/"data/raw")
    parser.add_argument("--verify-only",action="store_true")
    parser.add_argument("--manifest-out",type=Path)
    args=parser.parse_args()
    cfg=json.loads(args.config.read_text(encoding="utf-8"))
    args.raw_dir.mkdir(parents=True,exist_ok=True)
    records=[]
    for item in cfg["resources"]:
        result=acquire(item,args.raw_dir,args.verify_only)
        records.append(result);print(result["name"],result["mode"],result["bytes"],flush=True)
    if args.manifest_out:
        args.manifest_out.parent.mkdir(parents=True,exist_ok=True)
        args.manifest_out.write_text(json.dumps({"verified_at":datetime.now(timezone.utc).isoformat(),"resources":records},indent=2),encoding="utf-8")
    print(f"OK: {len(records)} recursos com SHA-256 conferido")
if __name__=="__main__":main()
