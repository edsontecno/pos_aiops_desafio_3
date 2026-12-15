"""As onze regras do baseline e a leitura de que cada uma depende."""

from __future__ import annotations

REGRAS: tuple[str, ...] = (
    "so.distribuicao",
    "so.versao_minima",
    "kernel.versao_minima",
    "servicos.ativos",
    "servicos.proibidos",
    "swap.habilitado",
    "portas_em_escuta.publicas_permitidas",
    "portas_em_escuta.somente_rede_interna",
    "chaves_ssh.emitidas_por",
    "ssh.login_de_root",
    "ntp.sincronizado",
)

LEITURA_DA_REGRA: dict[str, str] = {
    "so.distribuicao": "os",
    "so.versao_minima": "os",
    "kernel.versao_minima": "kernel",
    "servicos.ativos": "units",
    "servicos.proibidos": "units",
    "swap.habilitado": "swap",
    "portas_em_escuta.publicas_permitidas": "ports",
    "portas_em_escuta.somente_rede_interna": "ports",
    "chaves_ssh.emitidas_por": "keys",
    "ssh.login_de_root": "rootlogin",
    "ntp.sincronizado": "ntp",
}

SEVERIDADES: tuple[str, ...] = ("critico", "alto", "medio")
