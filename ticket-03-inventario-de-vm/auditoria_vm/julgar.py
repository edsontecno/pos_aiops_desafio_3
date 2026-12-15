"""Julgamento das onze regras a partir de fatos já coletados."""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass

from auditoria_vm.baseline import Baseline
from auditoria_vm.fatos import Fatos
from auditoria_vm.regras import LEITURA_DA_REGRA, REGRAS

_NUMERO = re.compile(r"\d+")


@dataclass
class Veredito:
    regra: str
    veredito: str
    esperado: object
    encontrado: object
    severidade: str | None = None
    motivo: str | None = None

    @property
    def esperado_md(self) -> str:
        return _md(self.esperado)

    @property
    def encontrado_md(self) -> str:
        if self.encontrado is None:
            return ""
        return _md(self.encontrado)


def _md(valor: object) -> str:
    if isinstance(valor, bool):
        return "true" if valor else "false"
    return str(valor)


def julgar(fatos: Fatos, baseline: Baseline) -> list[Veredito]:
    return [_julgar_regra(regra, fatos, baseline) for regra in REGRAS]


def codigo_saida(vereditos: list[Veredito]) -> int:
    if any(item.veredito == "desvio" for item in vereditos):
        return 1
    if any(item.veredito == "nao_verificado" for item in vereditos):
        return 2
    return 0


def _julgar_regra(regra: str, fatos: Fatos, baseline: Baseline) -> Veredito:
    leitura = LEITURA_DA_REGRA[regra]
    motivo = fatos.falhas.get(leitura)
    if motivo:
        return Veredito(
            regra=regra,
            veredito="nao_verificado",
            esperado=_esperado(regra, baseline),
            encontrado=None,
            motivo=motivo,
        )
    if regra == "so.distribuicao":
        return _so_distribuicao(fatos, baseline)
    if regra == "so.versao_minima":
        return _so_versao(fatos, baseline)
    if regra == "kernel.versao_minima":
        return _kernel(fatos, baseline)
    if regra == "servicos.ativos":
        return _servicos_ativos(fatos, baseline)
    if regra == "servicos.proibidos":
        return _servicos_proibidos(fatos, baseline)
    if regra == "swap.habilitado":
        return _swap(fatos, baseline)
    if regra == "portas_em_escuta.publicas_permitidas":
        return _portas_publicas(fatos, baseline)
    if regra == "portas_em_escuta.somente_rede_interna":
        return _portas_internas(fatos, baseline)
    if regra == "chaves_ssh.emitidas_por":
        return _chaves(fatos, baseline)
    if regra == "ssh.login_de_root":
        return _login_root(fatos, baseline)
    return _ntp(fatos, baseline)


def _esperado(regra: str, baseline: Baseline) -> object:
    if regra == "so.distribuicao":
        return baseline.distribuicao
    if regra == "so.versao_minima":
        return baseline.versao_minima_so
    if regra == "kernel.versao_minima":
        return baseline.versao_minima_kernel
    if regra == "servicos.ativos":
        return ", ".join(f"{nome} ativo" for nome in baseline.servicos_ativos)
    if regra == "servicos.proibidos":
        return ", ".join(f"{nome} inativo" for nome in baseline.servicos_proibidos)
    if regra == "swap.habilitado":
        return False
    if regra == "portas_em_escuta.publicas_permitidas":
        return ", ".join(str(porta) for porta in baseline.portas_publicas)
    if regra == "portas_em_escuta.somente_rede_interna":
        return ", ".join(f"{porta} na rede interna" for porta in baseline.portas_internas)
    if regra == "chaves_ssh.emitidas_por":
        return baseline.emissor
    if regra == "ssh.login_de_root":
        return False
    return True


def _conforme(regra: str, baseline: Baseline) -> Veredito:
    return Veredito(
        regra=regra,
        veredito="conforme",
        esperado=_esperado(regra, baseline),
        encontrado=None,
    )


def _desvio(regra: str, baseline: Baseline, esperado: object, encontrado: object) -> Veredito:
    return Veredito(
        regra=regra,
        veredito="desvio",
        esperado=esperado,
        encontrado=encontrado,
        severidade=baseline.severidade[regra],
    )


def _so_distribuicao(fatos: Fatos, baseline: Baseline) -> Veredito:
    distro = str((fatos.so or {}).get("distribuicao") or "").lower()
    if distro == baseline.distribuicao.lower():
        return _conforme("so.distribuicao", baseline)
    return _desvio("so.distribuicao", baseline, baseline.distribuicao, distro)


def _so_versao(fatos: Fatos, baseline: Baseline) -> Veredito:
    versao = str((fatos.so or {}).get("versao") or "")
    if _versao_gte(_componentes_so(versao), _componentes_so(baseline.versao_minima_so)):
        return _conforme("so.versao_minima", baseline)
    return _desvio("so.versao_minima", baseline, baseline.versao_minima_so, versao)


def _kernel(fatos: Fatos, baseline: Baseline) -> Veredito:
    versao = str((fatos.kernel or {}).get("versao") or "")
    if _versao_gte(_componentes_kernel(versao), _componentes_so(baseline.versao_minima_kernel)):
        return _conforme("kernel.versao_minima", baseline)
    return _desvio("kernel.versao_minima", baseline, baseline.versao_minima_kernel, versao)


def _servicos_ativos(fatos: Fatos, baseline: Baseline) -> Veredito:
    unidades = fatos.servicos or []
    ausentes = [nome for nome in baseline.servicos_ativos if not _unidade_ativa(unidades, nome)]
    if not ausentes:
        return _conforme("servicos.ativos", baseline)
    esperado = ", ".join(f"{nome} ativo" for nome in ausentes)
    if len(ausentes) == 1:
        encontrado = "ausente"
    else:
        encontrado = "ausente: " + ", ".join(ausentes)
    return _desvio("servicos.ativos", baseline, esperado, encontrado)


def _servicos_proibidos(fatos: Fatos, baseline: Baseline) -> Veredito:
    unidades = fatos.servicos or []
    presentes = [nome for nome in baseline.servicos_proibidos if _unidade_ativa(unidades, nome)]
    if not presentes:
        return _conforme("servicos.proibidos", baseline)
    esperado = ", ".join(f"{nome} inativo" for nome in presentes)
    encontrado = ", ".join(presentes)
    return _desvio("servicos.proibidos", baseline, esperado, encontrado)


def _swap(fatos: Fatos, baseline: Baseline) -> Veredito:
    swap = fatos.swap or {}
    habilitado = bool(swap.get("habilitado"))
    if habilitado == baseline.swap_habilitado:
        return _conforme("swap.habilitado", baseline)
    tamanho = swap.get("tamanho")
    if tamanho:
        encontrado = f"true ({tamanho})"
    else:
        encontrado = "true"
    return _desvio("swap.habilitado", baseline, False, encontrado)


def _portas_publicas(fatos: Fatos, baseline: Baseline) -> Veredito:
    internas = set(baseline.portas_internas)
    permitidas = set(baseline.portas_publicas)
    ruins = []
    for porta in fatos.portas or []:
        if not bind_publico(str(porta.get("bind", ""))):
            continue
        numero = int(porta["porta"])
        if numero in internas or numero in permitidas:
            continue
        ruins.append(f"{numero} em {porta.get('bind')}")
    if not ruins:
        return _conforme("portas_em_escuta.publicas_permitidas", baseline)
    esperado = ", ".join(str(porta) for porta in baseline.portas_publicas)
    return _desvio(
        "portas_em_escuta.publicas_permitidas",
        baseline,
        esperado,
        ", ".join(ruins),
    )


def _portas_internas(fatos: Fatos, baseline: Baseline) -> Veredito:
    achados: list[str] = []
    esperados: list[str] = []
    for numero in baseline.portas_internas:
        binds = [
            str(porta.get("bind"))
            for porta in fatos.portas or []
            if int(porta["porta"]) == numero and bind_publico(str(porta.get("bind", "")))
        ]
        if binds:
            esperados.append(f"{numero} na rede interna")
            achados.extend(f"{numero} em {bind}" for bind in binds)
    if not achados:
        return _conforme("portas_em_escuta.somente_rede_interna", baseline)
    return _desvio(
        "portas_em_escuta.somente_rede_interna",
        baseline,
        ", ".join(esperados),
        ", ".join(achados),
    )


def _chaves(fatos: Fatos, baseline: Baseline) -> Veredito:
    chaves = fatos.chaves or []
    if not chaves:
        return _desvio("chaves_ssh.emitidas_por", baseline, baseline.emissor, "nenhuma")
    ruins = []
    for chave in chaves:
        identificacao = str(chave.get("identificacao") or "").strip()
        if baseline.emissor not in identificacao:
            ruins.append(identificacao or "sem identificacao")
    if not ruins:
        return _conforme("chaves_ssh.emitidas_por", baseline)
    return _desvio("chaves_ssh.emitidas_por", baseline, baseline.emissor, ", ".join(ruins))


def _login_root(fatos: Fatos, baseline: Baseline) -> Veredito:
    valor = str(fatos.login_de_root or "").strip().lower()
    if valor == "no":
        return _conforme("ssh.login_de_root", baseline)
    return _desvio("ssh.login_de_root", baseline, False, fatos.login_de_root)


def _ntp(fatos: Fatos, baseline: Baseline) -> Veredito:
    sincronizado = bool((fatos.ntp or {}).get("sincronizado"))
    if sincronizado == baseline.ntp_sincronizado:
        return _conforme("ntp.sincronizado", baseline)
    return _desvio("ntp.sincronizado", baseline, True, False)


def _unidade_ativa(unidades: list, nome: str) -> bool:
    for unidade in unidades:
        if unidade.get("estado") != "active":
            continue
        if nome.endswith(".service") or nome.endswith(".socket"):
            if unidade.get("nome") == nome:
                return True
            continue
        if unidade.get("nome") == f"{nome}.service" and unidade.get("tipo") == "service":
            return True
    return False


def bind_publico(bind: str) -> bool:
    texto = bind.strip()
    # 0.0.0.0 e :: publicam em todas as interfaces. ipaddress os trata como não especificados.
    if texto in {"0.0.0.0", "::", "*"}:
        return True
    if "%" in texto:
        texto = texto.split("%", 1)[0]
    try:
        endereco = ipaddress.ip_address(texto)
    except ValueError:
        return True
    if endereco.is_loopback or endereco.is_private or endereco.is_link_local:
        return False
    if endereco.is_multicast or endereco.is_reserved:
        return False
    return True


def _componentes_so(texto: str) -> tuple[int, ...]:
    bruto = texto.strip().split()[0] if texto.strip() else ""
    partes = []
    for pedaco in bruto.split("."):
        if pedaco.isdigit():
            partes.append(int(pedaco))
        else:
            break
    return tuple(partes)


def _componentes_kernel(texto: str) -> tuple[int, ...]:
    base = texto.strip().split("-", 1)[0]
    return tuple(int(numero) for numero in _NUMERO.findall(base))


def _versao_gte(atual: tuple[int, ...], minima: tuple[int, ...]) -> bool:
    if not atual:
        return False
    tamanho = max(len(atual), len(minima))
    esquerda = atual + (0,) * (tamanho - len(atual))
    direita = minima + (0,) * (tamanho - len(minima))
    return esquerda >= direita
