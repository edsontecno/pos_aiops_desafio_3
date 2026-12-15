"""Fatos coletados de uma VM, separados de falha de leitura."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass
class Fatos:
    endereco: str
    hostname: str
    coletado_em: datetime
    so: dict | None
    kernel: dict | None
    servicos: list | None
    swap: dict | None
    portas: list | None
    chaves: list | None
    login_de_root: str | None
    ntp: dict | None
    falhas: dict[str, str]

    def inventario(self) -> dict:
        return {
            "so": self.so if self.so is not None else {"distribuicao": None, "versao": None},
            "kernel": self.kernel if self.kernel is not None else {"versao": None},
            "servicos": self.servicos,
            "swap": self.swap if self.swap is not None else {"habilitado": None, "tamanho": None},
            "portas_em_escuta": self.portas,
            "chaves_ssh": self.chaves,
            "ssh": {"login_de_root": self.login_de_root},
            "ntp": self.ntp if self.ntp is not None else {"sincronizado": None, "mecanismo": None},
        }
