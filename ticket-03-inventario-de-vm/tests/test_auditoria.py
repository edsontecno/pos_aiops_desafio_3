"""Testes da auditoria de uma VM contra o baseline."""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import yaml  # noqa: E402

from auditoria_vm.baseline import carregar_baseline  # noqa: E402
from auditoria_vm.cli import main  # noqa: E402
from auditoria_vm.coletar import (  # noqa: E402
    argv_ssh,
    caminho_known_hosts,
    classificar_stderr,
    interpretar_sessao,
    parse_chaves,
    parse_os,
    parse_portas,
    parse_swap,
    parse_units,
)
from auditoria_vm.emitir import emitir, render_json, render_md  # noqa: E402
from auditoria_vm.fatos import Fatos  # noqa: E402
from auditoria_vm.julgar import bind_publico, codigo_saida, julgar  # noqa: E402
from auditoria_vm.regras import REGRAS  # noqa: E402

BASELINE = carregar_baseline(ROOT / "docs" / "regras" / "baseline.yml")
INSTANTE = datetime(2026, 8, 12, 9, 14, 2, tzinfo=timezone.utc)
INSTANTE_2 = datetime(2026, 8, 12, 9, 15, 3, tzinfo=timezone.utc)
MOTIVO_PRIVILEGIO = "exige privilégio que o usuário da coleta não tem"

OS_RELEASE = """\
NAME="Ubuntu"
VERSION="22.04.4 LTS (Jammy Jellyfish)"
ID=ubuntu
VERSION_ID="22.04"
"""
UNITS_OK = """\
ssh.service loaded active running OpenSSH
containerd.service loaded active running containerd
node_exporter.service loaded active running node exporter
chrony.service loaded active running chrony
"""
PORTA_22 = 'tcp LISTEN 0 128 0.0.0.0:22 0.0.0.0:* users:(("sshd",pid=1,fd=3))'
PORTA_9100_PUBLICA = 'tcp LISTEN 0 128 0.0.0.0:9100 0.0.0.0:* users:(("node_exporter",pid=2,fd=3))'
PORTA_9100_LOOP = 'tcp LISTEN 0 128 127.0.0.1:9100 0.0.0.0:* users:(("node_exporter",pid=2,fd=3))'
CHAVE_PLATAFORMA = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIFakeKey platform@metacortex-platform"
SSHD_NO = "port 22\npermitrootlogin no\npubkeyauthentication yes\n"
NTP_CHRONY = "yes\nchrony\n"


def fatos_conformes(**mudancas) -> Fatos:
    fatos = Fatos(
        endereco="10.42.7.14",
        hostname="construct-node-14",
        coletado_em=INSTANTE,
        so={"distribuicao": "ubuntu", "versao": "22.04.4"},
        kernel={"versao": "6.8.0-45-generic"},
        servicos=[
            {"nome": "ssh.service", "tipo": "service", "estado": "active"},
            {"nome": "containerd.service", "tipo": "service", "estado": "active"},
            {"nome": "node_exporter.service", "tipo": "service", "estado": "active"},
            {"nome": "chrony.service", "tipo": "service", "estado": "active"},
        ],
        swap={"habilitado": False, "tamanho": None},
        portas=[{"porta": 22, "bind": "0.0.0.0", "processo": "sshd"}],
        chaves=[{"identificacao": "platform@metacortex-platform"}],
        login_de_root="no",
        ntp={"sincronizado": True, "mecanismo": "chrony"},
        falhas={},
    )
    return replace(fatos, **mudancas) if mudancas else fatos


def secao(nome: str, corpo: str = "", rc: int = 0) -> str:
    texto = corpo.rstrip("\n")
    miolo = f"{texto}\n" if texto else ""
    return f"@@AUDIT {nome}@@\n{miolo}@@RC {nome} {rc}@@\n"


def sessao_ok() -> str:
    return "".join(
        [
            secao("hostname", "construct-node-14"),
            secao("os", OS_RELEASE),
            secao("kernel", "6.8.0-45-generic"),
            secao("units", UNITS_OK),
            secao("swap", ""),
            secao("ports", PORTA_22),
            secao("keys", CHAVE_PLATAFORMA),
            secao("rootlogin", SSHD_NO),
            secao("ntp", NTP_CHRONY),
        ]
    )


def sessao_desvios() -> str:
    units = """\
ssh.service loaded active running OpenSSH
containerd.service loaded active running containerd
node_exporter.service loaded active running node exporter
telnet.socket loaded active listening telnet
"""
    return "".join(
        [
            secao("hostname", "construct-node-14"),
            secao("os", OS_RELEASE),
            secao("kernel", "5.15.0-118-generic"),
            secao("units", units),
            secao("swap", "/swapfile file 4G 0B -2"),
            secao("ports", PORTA_9100_PUBLICA),
            secao("keys", "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOutra alice@other"),
            secao("rootlogin", "permitrootlogin prohibit-password"),
            secao("ntp", "yes\nsystemd-timesyncd"),
        ]
    )


def sessao_nao_verificada() -> str:
    partes = [secao("hostname", "construct-node-14")]
    for nome in ("os", "kernel", "units", "swap", "ports", "keys", "rootlogin", "ntp"):
        partes.append(secao(nome, "Permission denied", rc=1))
    return "".join(partes)


def por_regra(vereditos):
    return {item.regra: item for item in vereditos}


def trecho(markdown: str, inicio: str, fim: str | None) -> str:
    parte = markdown.split(inicio, 1)[1]
    if fim:
        parte = parte.split(fim, 1)[0]
    return parte


def opcao(argv: list[str], nome: str) -> str | None:
    prefixo = nome + "="
    for indice, item in enumerate(argv):
        if item == "-o" and indice + 1 < len(argv) and argv[indice + 1].startswith(prefixo):
            return argv[indice + 1].split("=", 1)[1]
    return None


class BaselineTeste(unittest.TestCase):
    def test_pyyaml_le_baseline_v1_com_onze_regras(self):
        declarado = (ROOT / "requirements.txt").read_text(encoding="utf-8")
        self.assertIn("PyYAML", declarado)
        dados = yaml.safe_load((ROOT / "docs" / "regras" / "baseline.yml").read_text(encoding="utf-8"))
        self.assertEqual(dados["versao"], 1)
        regras = [regra for lista in dados["severidade"].values() for regra in lista]
        self.assertEqual(len(regras), 11)
        self.assertEqual(set(regras), set(REGRAS))
        carregado = carregar_baseline(ROOT / "docs" / "regras" / "baseline.yml")
        self.assertEqual(carregado.versao, 1)
        self.assertEqual(len(carregado.severidade), 11)


class JulgamentoTeste(unittest.TestCase):
    def test_ubuntu_22_04_4_conforme(self):
        vereditos = por_regra(julgar(fatos_conformes(), BASELINE))
        self.assertEqual(vereditos["so.distribuicao"].veredito, "conforme")
        self.assertEqual(vereditos["so.versao_minima"].veredito, "conforme")

    def test_distribuicao_que_nao_e_ubuntu_desvia_alto(self):
        fatos = fatos_conformes(so={"distribuicao": "debian", "versao": "22.04.4"})
        item = por_regra(julgar(fatos, BASELINE))["so.distribuicao"]
        self.assertEqual(item.veredito, "desvio")
        self.assertEqual(item.severidade, "alto")

    def test_kernel_abaixo_do_piso_desvia_medio(self):
        fatos = fatos_conformes(kernel={"versao": "5.15.0-118-generic"})
        item = por_regra(julgar(fatos, BASELINE))["kernel.versao_minima"]
        self.assertEqual(item.veredito, "desvio")
        self.assertEqual(item.severidade, "medio")
        self.assertEqual(item.encontrado, "5.15.0-118-generic")

    def test_sufixo_de_pacote_nao_muda_comparacao_do_kernel(self):
        acima = fatos_conformes(kernel={"versao": "6.5.0-generic"})
        no_piso = fatos_conformes(kernel={"versao": "6.5"})
        abaixo = fatos_conformes(kernel={"versao": "6.4.0-100-generic"})
        self.assertEqual(por_regra(julgar(acima, BASELINE))["kernel.versao_minima"].veredito, "conforme")
        self.assertEqual(por_regra(julgar(no_piso, BASELINE))["kernel.versao_minima"].veredito, "conforme")
        self.assertEqual(por_regra(julgar(abaixo, BASELINE))["kernel.versao_minima"].veredito, "desvio")

    def test_chrony_ausente(self):
        servicos = [item for item in fatos_conformes().servicos if item["nome"] != "chrony.service"]
        item = por_regra(julgar(fatos_conformes(servicos=servicos), BASELINE))["servicos.ativos"]
        self.assertEqual(item.veredito, "desvio")
        self.assertEqual(item.severidade, "alto")
        self.assertEqual(item.esperado, "chrony ativo")
        self.assertEqual(item.encontrado, "ausente")

    def test_dois_servicos_ausentes_sao_um_desvio(self):
        servicos = [
            item
            for item in fatos_conformes().servicos
            if item["nome"] not in {"chrony.service", "ssh.service"}
        ]
        vereditos = julgar(fatos_conformes(servicos=servicos), BASELINE)
        ativos = [item for item in vereditos if item.regra == "servicos.ativos"]
        self.assertEqual(len(ativos), 1)
        self.assertEqual(ativos[0].veredito, "desvio")
        self.assertIn("chrony", ativos[0].encontrado)
        self.assertIn("ssh", ativos[0].encontrado)

    def test_socket_proibido_ativo(self):
        servicos = list(fatos_conformes().servicos) + [
            {"nome": "telnet.socket", "tipo": "socket", "estado": "active"}
        ]
        item = por_regra(julgar(fatos_conformes(servicos=servicos), BASELINE))["servicos.proibidos"]
        self.assertEqual(item.veredito, "desvio")
        self.assertEqual(item.severidade, "alto")
        self.assertIn("telnet.socket", item.encontrado)

    def test_servico_extra_nao_gera_desvio(self):
        servicos = list(fatos_conformes().servicos) + [
            {"nome": "nginx.service", "tipo": "service", "estado": "active"}
        ]
        vereditos = julgar(fatos_conformes(servicos=servicos), BASELINE)
        self.assertTrue(all(item.veredito == "conforme" for item in vereditos))

    def test_swap_4g_critico(self):
        fatos = fatos_conformes(swap={"habilitado": True, "tamanho": "4G"})
        item = por_regra(julgar(fatos, BASELINE))["swap.habilitado"]
        self.assertEqual(item.veredito, "desvio")
        self.assertEqual(item.severidade, "critico")
        self.assertEqual(item.encontrado, "true (4G)")
        self.assertEqual(item.esperado_md, "false")

    def test_9100_em_todas_as_interfaces_so_na_regra_interna(self):
        portas = [
            {"porta": 22, "bind": "0.0.0.0", "processo": "sshd"},
            {"porta": 9100, "bind": "0.0.0.0", "processo": "node_exporter"},
        ]
        vereditos = por_regra(julgar(fatos_conformes(portas=portas), BASELINE))
        interna = vereditos["portas_em_escuta.somente_rede_interna"]
        publica = vereditos["portas_em_escuta.publicas_permitidas"]
        self.assertEqual(interna.veredito, "desvio")
        self.assertEqual(interna.severidade, "critico")
        self.assertEqual(interna.esperado, "9100 na rede interna")
        self.assertEqual(interna.encontrado, "9100 em 0.0.0.0")
        self.assertEqual(publica.veredito, "conforme")

    def test_9100_so_em_loopback_conforme(self):
        portas = [{"porta": 9100, "bind": "127.0.0.1", "processo": "node_exporter"}]
        item = por_regra(julgar(fatos_conformes(portas=portas), BASELINE))[
            "portas_em_escuta.somente_rede_interna"
        ]
        self.assertEqual(item.veredito, "conforme")

    def test_9100_em_endereco_privado_conforme(self):
        portas = [{"porta": 9100, "bind": "10.1.2.3", "processo": "node_exporter"}]
        item = por_regra(julgar(fatos_conformes(portas=portas), BASELINE))[
            "portas_em_escuta.somente_rede_interna"
        ]
        self.assertEqual(item.veredito, "conforme")

    def test_tabela_de_portas_vazia_nao_e_nao_verificado(self):
        vereditos = por_regra(julgar(fatos_conformes(portas=[]), BASELINE))
        self.assertEqual(vereditos["portas_em_escuta.publicas_permitidas"].veredito, "conforme")
        self.assertEqual(vereditos["portas_em_escuta.somente_rede_interna"].veredito, "conforme")

    def test_porta_publica_fora_da_lista(self):
        portas = [
            {"porta": 80, "bind": "0.0.0.0", "processo": "nginx"},
            {"porta": 443, "bind": "8.8.8.8", "processo": "nginx"},
            {"porta": 9100, "bind": "0.0.0.0", "processo": "node_exporter"},
        ]
        item = por_regra(julgar(fatos_conformes(portas=portas), BASELINE))[
            "portas_em_escuta.publicas_permitidas"
        ]
        self.assertEqual(item.veredito, "desvio")
        self.assertEqual(len([item]), 1)
        self.assertIn("80 em 0.0.0.0", item.encontrado)
        self.assertIn("443 em 8.8.8.8", item.encontrado)
        self.assertNotIn("9100", item.encontrado)

    def test_chave_de_outro_emissor(self):
        fatos = fatos_conformes(chaves=[{"identificacao": "alice@other"}])
        item = por_regra(julgar(fatos, BASELINE))["chaves_ssh.emitidas_por"]
        self.assertEqual(item.veredito, "desvio")
        self.assertEqual(item.severidade, "critico")

    def test_zero_chaves(self):
        item = por_regra(julgar(fatos_conformes(chaves=[]), BASELINE))["chaves_ssh.emitidas_por"]
        self.assertEqual(item.veredito, "desvio")
        self.assertEqual(item.severidade, "critico")
        self.assertEqual(item.encontrado, "nenhuma")

    def test_chave_sem_identificacao(self):
        item = por_regra(julgar(fatos_conformes(chaves=[{"identificacao": ""}]), BASELINE))[
            "chaves_ssh.emitidas_por"
        ]
        self.assertEqual(item.veredito, "desvio")
        self.assertEqual(item.severidade, "critico")

    def test_prohibit_password_desvia_alto(self):
        for valor in ("prohibit-password", "yes", "forced-commands-only"):
            item = por_regra(julgar(fatos_conformes(login_de_root=valor), BASELINE))["ssh.login_de_root"]
            self.assertEqual(item.veredito, "desvio", valor)
            self.assertEqual(item.severidade, "alto", valor)
            self.assertEqual(item.encontrado, valor)

    def test_timesyncd_sem_chrony(self):
        servicos = [item for item in fatos_conformes().servicos if item["nome"] != "chrony.service"]
        fatos = fatos_conformes(
            servicos=servicos,
            ntp={"sincronizado": True, "mecanismo": "systemd-timesyncd"},
        )
        vereditos = por_regra(julgar(fatos, BASELINE))
        self.assertEqual(vereditos["ntp.sincronizado"].veredito, "conforme")
        self.assertEqual(vereditos["servicos.ativos"].veredito, "desvio")

    def test_binds_publicos_e_privados(self):
        self.assertTrue(bind_publico("0.0.0.0"))
        self.assertTrue(bind_publico("::"))
        self.assertTrue(bind_publico("8.8.8.8"))
        self.assertTrue(bind_publico("*"))
        self.assertFalse(bind_publico("127.0.0.1"))
        self.assertFalse(bind_publico("::1"))
        self.assertFalse(bind_publico("10.0.0.1"))
        self.assertFalse(bind_publico("192.168.0.1"))
        self.assertFalse(bind_publico("172.16.5.4"))
        self.assertTrue(bind_publico("172.32.1.1"))

    def test_falha_de_leitura_nao_entra_em_conforme(self):
        fatos = fatos_conformes(
            login_de_root=None,
            falhas={"rootlogin": MOTIVO_PRIVILEGIO},
        )
        vereditos = julgar(fatos, BASELINE)
        item = por_regra(vereditos)["ssh.login_de_root"]
        self.assertEqual(item.veredito, "nao_verificado")
        self.assertIsNone(item.encontrado)
        self.assertIsNone(item.severidade)
        self.assertEqual(item.motivo, MOTIVO_PRIVILEGIO)
        self.assertNotIn("ssh.login_de_root", [v.regra for v in vereditos if v.veredito == "conforme"])
        self.assertEqual(por_regra(vereditos)["swap.habilitado"].veredito, "conforme")

    def test_falha_de_porta_nao_impede_julgar_swap(self):
        fatos = fatos_conformes(
            portas=None,
            swap={"habilitado": True, "tamanho": "4G"},
            falhas={"ports": "tempo de leitura esgotado"},
        )
        vereditos = por_regra(julgar(fatos, BASELINE))
        self.assertEqual(vereditos["portas_em_escuta.publicas_permitidas"].veredito, "nao_verificado")
        self.assertEqual(vereditos["portas_em_escuta.somente_rede_interna"].veredito, "nao_verificado")
        self.assertEqual(vereditos["swap.habilitado"].veredito, "desvio")
        self.assertEqual(vereditos["kernel.versao_minima"].veredito, "conforme")

    def test_codigos_de_saida(self):
        conformes = julgar(fatos_conformes(), BASELINE)
        self.assertEqual(codigo_saida(conformes), 0)
        com_desvio = julgar(
            fatos_conformes(
                kernel={"versao": "5.15.0-118-generic"},
                login_de_root=None,
                falhas={"rootlogin": MOTIVO_PRIVILEGIO},
            ),
            BASELINE,
        )
        self.assertEqual(codigo_saida(com_desvio), 1)
        self.assertTrue(any(item.veredito == "desvio" for item in com_desvio))
        self.assertTrue(any(item.veredito == "nao_verificado" for item in com_desvio))
        so_lacuna = julgar(
            fatos_conformes(login_de_root=None, falhas={"rootlogin": MOTIVO_PRIVILEGIO}),
            BASELINE,
        )
        self.assertEqual(codigo_saida(so_lacuna), 2)
        tudo_falho = julgar(
            fatos_conformes(
                so=None,
                kernel=None,
                servicos=None,
                swap=None,
                portas=None,
                chaves=None,
                login_de_root=None,
                ntp=None,
                falhas={
                    "os": "x",
                    "kernel": "x",
                    "units": "x",
                    "swap": "x",
                    "ports": "x",
                    "keys": "x",
                    "rootlogin": "x",
                    "ntp": "x",
                },
            ),
            BASELINE,
        )
        self.assertEqual(codigo_saida(tudo_falho), 2)
        self.assertTrue(all(item.veredito == "nao_verificado" for item in tudo_falho))


class LaudoTeste(unittest.TestCase):
    def test_json_no_formato_do_template(self):
        fatos = fatos_conformes(
            kernel={"versao": "5.15.0-118-generic"},
            swap={"habilitado": True, "tamanho": "4G"},
            login_de_root=None,
            falhas={"rootlogin": MOTIVO_PRIVILEGIO},
        )
        vereditos = julgar(fatos, BASELINE)
        documento = json.loads(render_json(fatos, vereditos))
        self.assertEqual(set(documento), {"host", "inventario", "conformidade", "resumo"})
        self.assertEqual(documento["host"]["endereco"], "10.42.7.14")
        self.assertEqual(documento["host"]["hostname"], "construct-node-14")
        self.assertEqual(documento["host"]["coletado_em"], "2026-08-12T09:14:02Z")
        self.assertEqual(documento["inventario"]["so"]["distribuicao"], "ubuntu")
        self.assertEqual(documento["inventario"]["kernel"]["versao"], "5.15.0-118-generic")
        self.assertEqual(documento["inventario"]["swap"], {"habilitado": True, "tamanho": "4G"})
        self.assertIsNone(documento["inventario"]["ssh"]["login_de_root"])
        regras = {item["regra"]: item for item in documento["conformidade"]}
        self.assertNotIn("so.distribuicao", regras)
        kernel = regras["kernel.versao_minima"]
        self.assertEqual(kernel["veredito"], "desvio")
        self.assertEqual(kernel["severidade"], "medio")
        self.assertNotIn("motivo", kernel)
        login = regras["ssh.login_de_root"]
        self.assertEqual(login["veredito"], "nao_verificado")
        self.assertIsNone(login["encontrado"])
        self.assertEqual(login["motivo"], MOTIVO_PRIVILEGIO)
        self.assertNotIn("severidade", login)
        self.assertEqual(login["esperado"], False)
        resumo = documento["resumo"]
        self.assertEqual(resumo["conforme"] + resumo["desvio"] + resumo["nao_verificado"], 11)
        self.assertEqual(resumo["por_severidade"]["medio"], 1)
        self.assertEqual(resumo["por_severidade"]["critico"], 1)
        self.assertNotIn("baseline", render_json(fatos, vereditos))

    def test_markdown_no_formato_do_template(self):
        fatos = fatos_conformes(
            kernel={"versao": "5.15.0-118-generic"},
            servicos=[item for item in fatos_conformes().servicos if item["nome"] != "chrony.service"],
            swap={"habilitado": True, "tamanho": "4G"},
            portas=[{"porta": 9100, "bind": "0.0.0.0", "processo": "node_exporter"}],
            login_de_root=None,
            falhas={"rootlogin": MOTIVO_PRIVILEGIO},
        )
        vereditos = julgar(fatos, BASELINE)
        texto = render_md(fatos, vereditos, BASELINE)
        linhas = texto.splitlines()
        self.assertEqual(linhas[0], "# Inventário de construct-node-14 (10.42.7.14)")
        self.assertEqual(linhas[1], "Coletado em 2026-08-12 09:14 UTC · baseline v1")
        desvios = trecho(texto, "## Desvios", "## Não verificado")
        self.assertIn("| crítico | swap.habilitado | false | true (4G) |", desvios)
        self.assertIn(
            "| crítico | portas_em_escuta.somente_rede_interna | 9100 na rede interna | 9100 em 0.0.0.0 |",
            desvios,
        )
        self.assertIn("| alto | servicos.ativos | chrony ativo | ausente |", desvios)
        self.assertIn("| médio | kernel.versao_minima | 6.5 | 5.15.0-118-generic |", desvios)
        posicoes = [
            desvios.index("swap.habilitado"),
            desvios.index("portas_em_escuta.somente_rede_interna"),
            desvios.index("servicos.ativos"),
            desvios.index("kernel.versao_minima"),
        ]
        self.assertEqual(posicoes, sorted(posicoes))
        lacunas = trecho(texto, "## Não verificado", "## Conforme")
        self.assertIn(f"| ssh.login_de_root | {MOTIVO_PRIVILEGIO} |", lacunas)
        conformes = texto.split("## Conforme", 1)[1].strip()
        self.assertIn(" · ", conformes)
        self.assertNotIn("ssh.login_de_root", conformes)
        self.assertNotIn("swap.habilitado", conformes)
        self.assertIn("so.distribuicao", conformes)

    def test_grava_arquivos_e_segunda_emissao_so_muda_o_instante(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            vereditos = julgar(fatos_conformes(), BASELINE)
            json_1, md_1 = emitir(fatos_conformes(), vereditos, BASELINE, pasta)
            self.assertEqual(json_1.name, "construct-node-14.json")
            self.assertEqual(md_1.name, "construct-node-14.md")
            outra = pasta / "segunda"
            fatos = fatos_conformes(coletado_em=INSTANTE_2)
            json_2, md_2 = emitir(fatos, vereditos, BASELINE, outra)
            primeiro = json_1.read_text(encoding="utf-8").replace("2026-08-12T09:14:02Z", "INSTANTE")
            segundo = json_2.read_text(encoding="utf-8").replace("2026-08-12T09:15:03Z", "INSTANTE")
            self.assertEqual(primeiro, segundo)
            md_a = md_1.read_text(encoding="utf-8").replace("2026-08-12 09:14", "INSTANTE")
            md_b = md_2.read_text(encoding="utf-8").replace("2026-08-12 09:15", "INSTANTE")
            self.assertEqual(md_a, md_b)

    def test_sem_hostname_o_arquivo_usa_o_endereco(self):
        with tempfile.TemporaryDirectory() as tmp:
            fatos = fatos_conformes(hostname="")
            json_path, md_path = emitir(fatos, julgar(fatos, BASELINE), BASELINE, tmp)
            self.assertEqual(json_path.name, "10.42.7.14.json")
            self.assertEqual(md_path.name, "10.42.7.14.md")
            self.assertTrue(md_path.read_text(encoding="utf-8").startswith("# Inventário de 10.42.7.14 (10.42.7.14)"))


class SessaoTeste(unittest.TestCase):
    def test_parsers_preenchem_o_inventario(self):
        so = parse_os(OS_RELEASE)
        self.assertEqual(so, {"distribuicao": "ubuntu", "versao": "22.04.4"})
        unidades = parse_units(UNITS_OK + "nginx.service loaded active running nginx\n")
        self.assertIn({"nome": "ssh.service", "tipo": "service", "estado": "active"}, unidades)
        self.assertIn({"nome": "nginx.service", "tipo": "service", "estado": "active"}, unidades)
        self.assertEqual(parse_swap(""), {"habilitado": False, "tamanho": None})
        self.assertEqual(parse_swap("/swapfile file 4G 0B -2"), {"habilitado": True, "tamanho": "4G"})
        portas = parse_portas("\n".join([PORTA_22, PORTA_9100_LOOP, "tcp LISTEN 0 128 [::]:9100 [::]:* users:((\"node_exporter\",pid=2,fd=5))"]))
        self.assertEqual(portas[0], {"porta": 22, "bind": "0.0.0.0", "processo": "sshd"})
        self.assertEqual(portas[1]["bind"], "127.0.0.1")
        self.assertEqual(portas[2], {"porta": 9100, "bind": "::", "processo": "node_exporter"})
        chaves = parse_chaves(
            "# comentario\n" + CHAVE_PLATAFORMA + "\nrestrict ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIXxxx platform@metacortex-platform\n"
        )
        self.assertEqual(len(chaves), 2)
        self.assertTrue(all("metacortex-platform" in item["identificacao"] for item in chaves))
        fatos = interpretar_sessao("10.42.7.14", INSTANTE, 0, sessao_ok(), "")
        inventario = fatos.inventario()
        self.assertEqual(fatos.hostname, "construct-node-14")
        self.assertEqual(inventario["so"]["versao"], "22.04.4")
        self.assertEqual(inventario["kernel"]["versao"], "6.8.0-45-generic")
        self.assertTrue(all(item["tipo"] in {"service", "socket"} for item in inventario["servicos"]))
        self.assertEqual(inventario["swap"]["habilitado"], False)
        self.assertEqual(inventario["portas_em_escuta"][0]["porta"], 22)
        self.assertEqual(inventario["chaves_ssh"][0]["identificacao"], "platform@metacortex-platform")
        self.assertEqual(inventario["ssh"]["login_de_root"], "no")
        self.assertEqual(inventario["ntp"], {"sincronizado": True, "mecanismo": "chrony"})
        self.assertEqual(fatos.falhas, {})

    def test_argv_isola_a_config_pessoal_e_a_chave_de_host(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            for cache_home in (None, pasta / "xdg"):
                ambiente = {"HOME": str(pasta / "home"), "PATH": "/usr/bin"}
                if cache_home is not None:
                    ambiente["XDG_CACHE_HOME"] = str(cache_home)
                known = caminho_known_hosts(ambiente)
                argv = argv_ssh("ssh", "ops", "10.42.7.14", str(pasta / "id_ed25519"), known)
                self.assertEqual(argv[0], "ssh")
                self.assertEqual(argv[argv.index("-F") + 1], "/dev/null")
                self.assertNotIn(".ssh/config", " ".join(argv))
                self.assertEqual(argv[argv.index("-p") + 1], "22")
                self.assertIn("-T", argv)
                self.assertIn("RequestTTY=no", argv)
                self.assertIn("ConnectTimeout=10", argv)
                self.assertEqual(opcao(argv, "UserKnownHostsFile"), str(known))
                self.assertEqual(opcao(argv, "IdentityFile"), str(pasta / "id_ed25519"))
                self.assertNotIn("sudo", argv[-1])
                self.assertIn("timeout -k 1s 15s", argv[-1])
                self.assertGreaterEqual(argv[-1].count("\nsection "), 8)
                self.assertTrue(str(known).endswith("/auditoria-vm/known_hosts"))
                if cache_home is None:
                    self.assertIn("/.cache/auditoria-vm/known_hosts", str(known))
                else:
                    self.assertTrue(str(known).startswith(str(cache_home)))


class CliTeste(unittest.TestCase):
    def test_help_nao_abre_ssh(self):
        chamado = {"sim": False}

        def executar(argv, timeout):
            chamado["sim"] = True
            raise AssertionError("ssh nao deveria abrir")

        saida = io.StringIO()
        with contextlib.redirect_stdout(saida):
            codigo = main(["--help"], executar=executar)
        self.assertEqual(codigo, 0)
        self.assertIn("endereco", saida.getvalue())
        self.assertFalse(chamado["sim"])
        concluido = subprocess.run(
            [sys.executable, "-m", "auditoria_vm", "--help"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        self.assertEqual(concluido.returncode, 0)
        self.assertIn("usage", concluido.stdout.lower())

    def test_host_conforme_codigo_0(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            codigo, _ = self._rodar(pasta, sessao_ok())
            self.assertEqual(codigo, 0)
            documento = json.loads((pasta / "construct-node-14.json").read_text(encoding="utf-8"))
            self.assertEqual(documento["resumo"]["desvio"], 0)
            self.assertEqual(documento["resumo"]["conforme"], 11)
            self.assertEqual(documento["conformidade"], [])
            markdown = (pasta / "construct-node-14.md").read_text(encoding="utf-8")
            desvios = trecho(markdown, "## Desvios", "## Não verificado")
            self.assertNotIn("so.", desvios)
            self.assertNotIn("kernel.", desvios)
            self.assertIn("so.distribuicao · ", markdown)

    def test_host_com_desvios_traz_severidade_do_baseline(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            codigo, _ = self._rodar(pasta, sessao_desvios())
            self.assertEqual(codigo, 1)
            documento = json.loads((pasta / "construct-node-14.json").read_text(encoding="utf-8"))
            markdown = (pasta / "construct-node-14.md").read_text(encoding="utf-8")
            self.assertEqual(
                documento["resumo"]["conforme"]
                + documento["resumo"]["desvio"]
                + documento["resumo"]["nao_verificado"],
                11,
            )
            for item in documento["conformidade"]:
                self.assertEqual(item["severidade"], BASELINE.severidade[item["regra"]])
                rotulo = {"critico": "crítico", "alto": "alto", "medio": "médio"}[item["severidade"]]
                self.assertIn(f"| {rotulo} | {item['regra']} |", markdown)
            self.assertIn("crítico", markdown)
            self.assertIn("alto", markdown)
            self.assertIn("médio", markdown)
            self.assertIn("ntp.sincronizado", markdown.split("## Conforme", 1)[1])
            self.assertNotIn("chrony.service", markdown.split("## Conforme", 1)[1])

    def test_so_nao_verificado_codigo_2_fora_de_conforme(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            codigo, _ = self._rodar(pasta, sessao_nao_verificada())
            self.assertEqual(codigo, 2)
            documento = json.loads((pasta / "construct-node-14.json").read_text(encoding="utf-8"))
            self.assertEqual(documento["resumo"]["desvio"], 0)
            self.assertEqual(documento["resumo"]["nao_verificado"], 11)
            self.assertEqual(documento["resumo"]["conforme"], 0)
            self.assertEqual(documento["resumo"]["por_severidade"], {"critico": 0, "alto": 0, "medio": 0})
            markdown = (pasta / "construct-node-14.md").read_text(encoding="utf-8")
            conformes = markdown.split("## Conforme", 1)[1]
            for regra in REGRAS:
                self.assertNotIn(regra, conformes)
                self.assertIn(regra, markdown.split("## Não verificado", 1)[1])

    def test_permissao_no_login_de_root_nao_impede_o_swap(self):
        bruto = sessao_ok().replace(secao("rootlogin", SSHD_NO), secao("rootlogin", "Permission denied", rc=1))
        bruto = bruto.replace(secao("swap", ""), secao("swap", "/swapfile file 4G 0B -2"))
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            codigo, _ = self._rodar(pasta, bruto)
            self.assertEqual(codigo, 1)
            documento = json.loads((pasta / "construct-node-14.json").read_text(encoding="utf-8"))
            regras = {item["regra"]: item for item in documento["conformidade"]}
            self.assertEqual(regras["ssh.login_de_root"]["veredito"], "nao_verificado")
            self.assertIsNone(regras["ssh.login_de_root"]["encontrado"])
            self.assertEqual(regras["swap.habilitado"]["veredito"], "desvio")
            self.assertEqual(regras["swap.habilitado"]["encontrado"], "true (4G)")

    def test_falhas_de_sessao_codigo_3_sem_laudo_novo(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            chave = pasta / "segredo" / "id_ed25519"
            chave.parent.mkdir()
            chave.write_text("-----BEGIN OPENSSH PRIVATE KEY-----\nMATERIALSECRETO\n-----END OPENSSH PRIVATE KEY-----\n", encoding="utf-8")
            (pasta / "construct-node-14.json").write_text("laudo-antigo\n", encoding="utf-8")
            (pasta / "10.42.7.14.md").write_text("laudo-antigo\n", encoding="utf-8")
            ambiente = {"HOME": str(pasta / "home"), "PATH": os.environ.get("PATH", ""), "XDG_CACHE_HOME": str(pasta / "cache")}
            casos = [
                ("Permission denied (publickey).", 255, "credencial recusada"),
                ("ssh: connect to host 10.9.9.9 port 22: No route to host", 255, "endereço incorreto"),
                ("ssh: connect to host 10.9.9.9 port 22: Connection refused", 255, "SSH indisponível"),
                ("ssh: connect to host 10.42.7.14 port 22: Connection timed out", 255, "espera da conexão esgotada"),
            ]
            for stderr, rc, esperado in casos:
                chamadas = {"n": 0}

                def executar(argv, timeout, stderr=stderr, rc=rc):
                    chamadas["n"] += 1
                    self.assertEqual(len(argv), len(argv_ssh("ssh", "ops", "10.42.7.14", str(chave), caminho_known_hosts(ambiente))))
                    return subprocess.CompletedProcess(argv, rc, stdout="", stderr=stderr + "\n" + str(chave) + "\nMATERIALSECRETO\n")

                erro = io.StringIO()
                with contextlib.redirect_stderr(erro):
                    codigo = main(
                        ["--endereco", "10.42.7.14", "--usuario", "ops", "--chave", str(chave), "--baseline", str(ROOT / "docs" / "regras" / "baseline.yml")],
                        executar=executar,
                        destino=pasta,
                        ambiente=ambiente,
                        agora=lambda: INSTANTE,
                    )
                texto = erro.getvalue()
                self.assertEqual(codigo, 3, esperado)
                self.assertEqual(texto.strip(), esperado)
                self.assertNotIn("\n", texto.strip())
                self.assertNotIn("Traceback", texto)
                self.assertNotIn(str(chave), texto)
                self.assertNotIn("MATERIALSECRETO", texto)
                self.assertNotIn("BEGIN OPENSSH PRIVATE KEY", texto)
                self.assertEqual((pasta / "construct-node-14.json").read_text(encoding="utf-8"), "laudo-antigo\n")
                self.assertEqual((pasta / "10.42.7.14.md").read_text(encoding="utf-8"), "laudo-antigo\n")
                self.assertEqual(chamadas["n"], 1)
                self.assertFalse(list(pasta.glob("*.log")))

    def test_chave_baseline_e_argumento_ausentes(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            chave = pasta / "id_ed25519"
            chave.write_text("chave\n", encoding="utf-8")

            def falhar(argv, timeout):
                raise AssertionError("ssh nao deveria abrir")

            casos = [
                (["--usuario", "ops", "--chave", str(chave)], "argumento ausente: endereco"),
                (["--endereco", "10.42.7.14", "--chave", str(chave)], "argumento ausente: usuario"),
                (["--endereco", "10.42.7.14", "--usuario", "ops"], "argumento ausente: chave"),
                (
                    ["--endereco", "10.42.7.14", "--usuario", "ops", "--chave", str(pasta / "nao-existe")],
                    "arquivo de chave ilegível",
                ),
                (
                    ["--endereco", "10.42.7.14", "--usuario", "ops", "--chave", str(chave), "--baseline", str(pasta / "ausente.yml")],
                    "baseline não pôde ser lido",
                ),
            ]
            for argv, esperado in casos:
                erro = io.StringIO()
                with contextlib.redirect_stderr(erro):
                    codigo = main(argv, executar=falhar, destino=pasta, ambiente={"HOME": str(pasta), "PATH": "/usr/bin"})
                texto = erro.getvalue()
                self.assertEqual(codigo, 3, esperado)
                self.assertEqual(texto.strip(), esperado)
                self.assertNotIn("Traceback", texto)
                self.assertNotIn(str(chave), texto)
                self.assertEqual(list(pasta.glob("*.json")), [])

    def test_cliente_ssh_ausente(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            chave = pasta / "id_ed25519"
            chave.write_text("chave\n", encoding="utf-8")
            erro = io.StringIO()
            with contextlib.redirect_stderr(erro):
                codigo = main(
                    ["--endereco", "10.42.7.14", "--usuario", "ops", "--chave", str(chave), "--baseline", str(ROOT / "docs" / "regras" / "baseline.yml")],
                    destino=pasta,
                    ambiente={"HOME": str(pasta), "PATH": str(pasta / "sem-binarios"), "XDG_CACHE_HOME": str(pasta / "cache")},
                )
            self.assertEqual(codigo, 3)
            self.assertEqual(erro.getvalue().strip(), "cliente SSH ausente")
            self.assertEqual(list(pasta.glob("*.json")), [])

    def test_uma_sessao_grava_no_diretorio_de_trabalho(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            chave = pasta / "id_ed25519"
            chave.write_text("-----BEGIN OPENSSH PRIVATE KEY-----\nMATERIALSECRETO\n-----END OPENSSH PRIVATE KEY-----\n", encoding="utf-8")
            chamadas = []

            def executar(argv, timeout):
                chamadas.append(argv)
                known = opcao(argv, "UserKnownHostsFile")
                self.assertTrue(Path(known).parent.is_dir())
                Path(known).write_text("ssh-ed25519 AAAA hostkey\n", encoding="utf-8")
                return subprocess.CompletedProcess(argv, 0, stdout=sessao_ok(), stderr="Warning: Permanently added")

            anterior = os.getcwd()
            try:
                os.chdir(pasta)
                erro = io.StringIO()
                with contextlib.redirect_stderr(erro):
                    codigo = main(
                        ["--endereco", "10.42.7.14", "--usuario", "ops", "--chave", str(chave), "--baseline", str(ROOT / "docs" / "regras" / "baseline.yml")],
                        executar=executar,
                        ambiente={"HOME": str(pasta / "home"), "PATH": "/usr/bin", "XDG_CACHE_HOME": str(pasta / "cache")},
                        agora=lambda: INSTANTE,
                    )
            finally:
                os.chdir(anterior)
            self.assertEqual(codigo, 0)
            self.assertEqual(len(chamadas), 1)
            self.assertEqual(erro.getvalue(), "")
            known = Path(pasta / "cache" / "auditoria-vm" / "known_hosts")
            self.assertIn("hostkey", known.read_text(encoding="utf-8"))
            laudo = (pasta / "construct-node-14.json").read_text(encoding="utf-8")
            humano = (pasta / "construct-node-14.md").read_text(encoding="utf-8")
            self.assertNotIn(str(chave), laudo)
            self.assertNotIn(str(chave), humano)
            self.assertNotIn("MATERIALSECRETO", laudo + humano)
            self.assertFalse(list(pasta.rglob("*.log")))

    def test_classificacao_nao_repete_stderr_cru(self):
        self.assertEqual(classificar_stderr("Permission denied (publickey).", 255), "credencial recusada")
        self.assertEqual(classificar_stderr("Connection refused", 255), "SSH indisponível")
        self.assertEqual(classificar_stderr("No route to host", 255), "endereço incorreto")
        self.assertEqual(classificar_stderr("Connection timed out", 255), "espera da conexão esgotada")

    def _rodar(self, pasta: Path, stdout: str):
        chave = pasta / "id_ed25519"
        chave.write_text("chave\n", encoding="utf-8")
        chamadas = []

        def executar(argv, timeout):
            chamadas.append(argv)
            return subprocess.CompletedProcess(argv, 0, stdout=stdout, stderr="")

        codigo = main(
            ["--endereco", "10.42.7.14", "--usuario", "ops", "--chave", str(chave), "--baseline", str(ROOT / "docs" / "regras" / "baseline.yml")],
            executar=executar,
            destino=pasta,
            ambiente={"HOME": str(pasta / "home"), "PATH": "/usr/bin", "XDG_CACHE_HOME": str(pasta / "cache")},
            agora=lambda: INSTANTE,
        )
        return codigo, chamadas


if __name__ == "__main__":
    unittest.main()
