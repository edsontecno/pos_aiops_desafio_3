"""Entrada de linha de comando. Uma execução, uma VM, dois laudos."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Mapping
from datetime import datetime
from pathlib import Path

from auditoria_vm.baseline import BaselineIlegivel, carregar_baseline
from auditoria_vm.coletar import Executar, FalhaAuditoria, chave_legivel, coletar
from auditoria_vm.emitir import emitir
from auditoria_vm.julgar import codigo_saida, julgar


def construir_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="auditoria_vm",
        description="Audita uma VM contra o baseline do parque e grava o laudo em JSON e Markdown.",
    )
    parser.add_argument("--endereco", help="Endereço da VM")
    parser.add_argument("--usuario", help="Usuário SSH")
    parser.add_argument("--chave", help="Arquivo da chave privada")
    parser.add_argument(
        "--baseline",
        default="docs/regras/baseline.yml",
        help="Baseline YAML (padrão: docs/regras/baseline.yml)",
    )
    return parser


def main(
    argv: list[str] | None = None,
    *,
    executar: Executar | None = None,
    destino: str | Path | None = None,
    ambiente: Mapping[str, str] | None = None,
    agora: Callable[[], datetime] | None = None,
) -> int:
    if argv is None:
        argv = sys.argv[1:]
    parser = construir_parser()
    if "-h" in argv or "--help" in argv:
        parser.print_help(sys.stdout)
        return 0
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        codigo = exc.code
        return codigo if isinstance(codigo, int) else 2
    try:
        return _executar(args, executar=executar, destino=destino, ambiente=ambiente, agora=agora)
    except FalhaAuditoria as exc:
        _erro(exc.mensagem)
        return 3
    except Exception:
        _erro("não foi possível auditar a VM")
        return 3


def _executar(args: argparse.Namespace, *, executar, destino, ambiente, agora) -> int:
    faltando = []
    if not args.endereco:
        faltando.append("endereco")
    if not args.usuario:
        faltando.append("usuario")
    if not args.chave:
        faltando.append("chave")
    if faltando:
        _erro("argumento ausente: " + ", ".join(faltando))
        return 3
    try:
        baseline = carregar_baseline(args.baseline)
    except BaselineIlegivel:
        _erro("baseline não pôde ser lido")
        return 3
    if not chave_legivel(args.chave):
        _erro("arquivo de chave ilegível")
        return 3
    fatos = coletar(
        args.endereco,
        args.usuario,
        args.chave,
        executar=executar,
        ambiente=ambiente,
        agora=agora,
    )
    vereditos = julgar(fatos, baseline)
    emitir(fatos, vereditos, baseline, Path(destino) if destino is not None else Path.cwd())
    return codigo_saida(vereditos)


def _erro(mensagem: str) -> None:
    print(mensagem, file=sys.stderr)
