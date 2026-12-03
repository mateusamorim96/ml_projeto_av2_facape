"""Executa o notebook em kernel real e registra a evidencia."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import platform
import sys
import tempfile
import nbformat
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--processed-dir", type=Path, required=True)
    args = parser.parse_args()
    path = ROOT/"notebooks/01-eda-dengue-pernambuco.ipynb"
    notebook = nbformat.read(path, as_version=4)
    with tempfile.TemporaryDirectory(prefix="g03-jupyter-") as tmp:
        temporary = Path(tmp)
        kernel = temporary/"kernels/g03-e3"
        kernel.mkdir(parents=True)
        (kernel/"kernel.json").write_text(json.dumps({
            "argv": [sys.executable, "-B", "-m", "ipykernel_launcher", "-f", "{connection_file}"],
            "display_name": "G03 E3", "language": "python",
        }), "utf-8")
        environment = {
            "JUPYTER_PATH": str(temporary),
            "JUPYTER_RUNTIME_DIR": str(temporary/"runtime"),
            "JUPYTER_CONFIG_DIR": str(temporary/"config"),
            "IPYTHONDIR": str(temporary/"ipython"),
            "MPLCONFIGDIR": str(temporary/"matplotlib"),
            "G03_PROCESSED_DIR": str(args.processed_dir.resolve()),
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        for key in ["JUPYTER_RUNTIME_DIR", "JUPYTER_CONFIG_DIR", "IPYTHONDIR", "MPLCONFIGDIR"]:
            Path(environment[key]).mkdir(parents=True, exist_ok=True)
        previous = {k: os.environ.get(k) for k in environment}
        try:
            os.environ.update(environment)
            NotebookClient(notebook, timeout=300, kernel_name="g03-e3").execute(
                cwd=str(ROOT), env=dict(os.environ)
            )
        finally:
            for k, v in previous.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
    code = [c for c in notebook.cells if c.cell_type == "code"]
    if any(c.execution_count is None for c in code):
        raise ValueError("Celula nao executada")
    errors = [o for c in code for o in c.outputs if o.output_type == "error"]
    if errors:
        raise ValueError("Notebook contem erros")
    images = sum("image/png" in o.get("data", {}) for c in code for o in c.outputs)
    if images != 5:
        raise ValueError(f"Esperadas cinco figuras; obtidas {images}")
    nbformat.validate(notebook)
    path.write_text(nbformat.writes(notebook), encoding="utf-8", newline="\n")
    evidence = {
        "notebook": str(path.relative_to(ROOT)).replace("\\", "/"),
        "notebook_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "runner_sha256": hashlib.sha256(Path(__file__).read_text("utf-8").encode("utf-8")).hexdigest(),
        "python": platform.python_version(),
        "code_cells_executed": len(code),
        "execution_counts": [c.execution_count for c in code],
        "png_outputs": images, "error_outputs": 0,
        "kernel_execution": True,
        "data_scope": "somente desenvolvimento; SHA-256 do CSV conferido",
    }
    (ROOT/"reports/notebook-e3.json").write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2), "utf-8"
    )
    print(json.dumps(evidence, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
