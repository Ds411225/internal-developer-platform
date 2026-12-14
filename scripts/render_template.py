#!/usr/bin/env python3
"""Renderiza o skeleton do template Backstage localmente (mesma sintaxe ${{ }} / {% %}).

Usado no CI para provar que o golden path gera um serviço que passa nos testes,
builda, e é aceito pelas políticas da plataforma num cluster real.
"""
from __future__ import annotations

import argparse
import pathlib
import shutil

import jinja2
import yaml


def render(skeleton: pathlib.Path, out: pathlib.Path, values: dict) -> list[pathlib.Path]:
    env = jinja2.Environment(
        variable_start_string="${{",
        variable_end_string="}}",
        undefined=jinja2.StrictUndefined,
        keep_trailing_newline=True,
    )
    if out.exists():
        shutil.rmtree(out)
    written = []
    for src in sorted(p for p in skeleton.rglob("*") if p.is_file()):
        rel = src.relative_to(skeleton)
        dst = out / env.from_string(str(rel)).render(values=values)
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(env.from_string(src.read_text()).render(values=values))
        written.append(dst)
    return written


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--template", default="backstage/templates/python-service")
    ap.add_argument("--values", required=True, help="YAML com os parâmetros do formulário")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    values = yaml.safe_load(pathlib.Path(a.values).read_text())
    files = render(pathlib.Path(a.template) / "skeleton", pathlib.Path(a.out), values)
    print(f"{len(files)} arquivos gerados em {a.out}")


if __name__ == "__main__":
    main()
