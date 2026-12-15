"""Leitura do baseline YAML."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

from auditoria_vm.regras import REGRAS, SEVERIDADES


class BaselineIlegivel(Exception):
    """O arquivo do baseline não pôde ser lido ou não tem as onze regras."""


@dataclass(frozen=True)
class Baseline:
    versao: int
    distribuicao: str
    versao_minima_so: str
    versao_minima_kernel: str
    servicos_ativos: tuple[str, ...]
    servicos_proibidos: tuple[str, ...]
    swap_habilitado: bool
    portas_publicas: tuple[int, ...]
    portas_internas: tuple[int, ...]
    emissor: str
    login_de_root: bool
    ntp_sincronizado: bool
    severidade: dict[str, str]


def carregar_baseline(caminho: str | Path) -> Baseline:
    try:
        texto = Path(caminho).read_text(encoding="utf-8")
        dados = yaml.safe_load(texto)
        return interpretar(dados)
    except BaselineIlegivel:
        raise
    except Exception as exc:
        raise BaselineIlegivel from exc


def interpretar(dados: object) -> Baseline:
    if not isinstance(dados, dict):
        raise BaselineIlegivel
    try:
        versao = dados["versao"]
        if not isinstance(versao, int):
            raise BaselineIlegivel
        esperado = dados["esperado"]
        so = esperado["so"]
        kernel = esperado["kernel"]
        servicos = esperado["servicos"]
        swap = esperado["swap"]
        portas = esperado["portas_em_escuta"]
        chaves = esperado["chaves_ssh"]
        ssh = esperado["ssh"]
        ntp = esperado["ntp"]
        severidade = _severidade(dados["severidade"])
        return Baseline(
            versao=versao,
            distribuicao=str(so["distribuicao"]),
            versao_minima_so=str(so["versao_minima"]),
            versao_minima_kernel=str(kernel["versao_minima"]),
            servicos_ativos=tuple(str(item) for item in servicos["ativos"]),
            servicos_proibidos=tuple(str(item) for item in servicos["proibidos"]),
            swap_habilitado=bool(swap["habilitado"]),
            portas_publicas=tuple(int(item) for item in portas["publicas_permitidas"]),
            portas_internas=tuple(int(item) for item in portas["somente_rede_interna"]),
            emissor=str(chaves["emitidas_por"]),
            login_de_root=bool(ssh["login_de_root"]),
            ntp_sincronizado=bool(ntp["sincronizado"]),
            severidade=severidade,
        )
    except BaselineIlegivel:
        raise
    except (KeyError, TypeError, ValueError) as exc:
        raise BaselineIlegivel from exc


def _severidade(bruto: object) -> dict[str, str]:
    if not isinstance(bruto, dict):
        raise BaselineIlegivel
    mapa: dict[str, str] = {}
    for nivel, regras in bruto.items():
        if nivel not in SEVERIDADES or not isinstance(regras, list):
            raise BaselineIlegivel
        for regra in regras:
            if regra in mapa or regra not in REGRAS:
                raise BaselineIlegivel
            mapa[str(regra)] = str(nivel)
    if set(mapa) != set(REGRAS):
        raise BaselineIlegivel
    return mapa
