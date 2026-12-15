"""Sessão OpenSSH somente leitura e leitura dos fatos."""

from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
from collections.abc import Callable, Mapping
from datetime import datetime, timezone
from pathlib import Path

from auditoria_vm.fatos import Fatos

TIMEOUT_CONEXAO = 10
TIMEOUT_LEITURA = 15
_PROBES = 9
TIMEOUT_PROCESSO = TIMEOUT_CONEXAO + TIMEOUT_LEITURA * _PROBES + 20

SECOES = ("hostname", "os", "kernel", "units", "swap", "ports", "keys", "rootlogin", "ntp")

_SECTION = re.compile(
    r"@@AUDIT (?P<name>[a-z]+)@@\n(?P<body>.*?)@@RC (?P=name) (?P<rc>\d+)@@",
    re.DOTALL,
)
_TIPOS_CHAVE = (
    "ssh-rsa",
    "ssh-ed25519",
    "ssh-dss",
    "ecdsa-sha2-nistp256",
    "ecdsa-sha2-nistp384",
    "ecdsa-sha2-nistp521",
    "sk-ssh-ed25519@openssh.com",
    "sk-ecdsa-sha2-nistp256@openssh.com",
)
_PROCESSO = re.compile(r'users:\(\("([^"]+)"')

Executar = Callable[[list[str], int], subprocess.CompletedProcess[str]]


class FalhaAuditoria(Exception):
    def __init__(self, mensagem: str) -> None:
        self.mensagem = mensagem
        super().__init__(mensagem)


def caminho_known_hosts(ambiente: Mapping[str, str]) -> Path:
    xdg = (ambiente.get("XDG_CACHE_HOME") or "").strip()
    if xdg:
        raiz = Path(xdg)
    else:
        home = (ambiente.get("HOME") or "").strip() or str(Path.home())
        raiz = Path(home) / ".cache"
    return raiz / "auditoria-vm" / "known_hosts"


def comando_remoto() -> str:
    script = Path(__file__).with_name("remoto.sh").read_text(encoding="utf-8")
    return "bash --noprofile --norc -c " + shlex.quote(script)


def argv_ssh(
    ssh_bin: str,
    usuario: str,
    endereco: str,
    chave: str,
    known_hosts: Path,
) -> list[str]:
    opcoes = [
        "BatchMode=yes",
        "IdentitiesOnly=yes",
        f"IdentityFile={chave}",
        f"UserKnownHostsFile={known_hosts}",
        "GlobalKnownHostsFile=/dev/null",
        "StrictHostKeyChecking=accept-new",
        f"ConnectTimeout={TIMEOUT_CONEXAO}",
        "ConnectionAttempts=1",
        "PreferredAuthentications=publickey",
        "PasswordAuthentication=no",
        "KbdInteractiveAuthentication=no",
        "NumberOfPasswordPrompts=0",
        "PubkeyAuthentication=yes",
        "ForwardAgent=no",
        "ForwardX11=no",
        "ClearAllForwardings=yes",
        "RequestTTY=no",
        "IdentityAgent=none",
        "LogLevel=ERROR",
        "UpdateHostKeys=no",
        "HashKnownHosts=no",
    ]
    argv = [ssh_bin, "-F", "/dev/null", "-p", "22", "-T"]
    for opcao in opcoes:
        argv.extend(["-o", opcao])
    argv.append(f"{usuario}@{endereco}")
    argv.append(comando_remoto())
    return argv


def coletar(
    endereco: str,
    usuario: str,
    chave: str,
    *,
    executar: Executar | None = None,
    ambiente: Mapping[str, str] | None = None,
    agora: Callable[[], datetime] | None = None,
) -> Fatos:
    ambiente = ambiente if ambiente is not None else os.environ
    instante = (agora or _agora)()
    known_hosts = caminho_known_hosts(ambiente)
    known_hosts.parent.mkdir(parents=True, exist_ok=True)
    if executar is None:
        ssh_bin = _resolver_ssh(ambiente)
        executar = _executar_padrao
    else:
        ssh_bin = "ssh"
    argv = argv_ssh(ssh_bin, usuario, endereco, chave, known_hosts)
    try:
        concluido = executar(argv, TIMEOUT_PROCESSO)
    except subprocess.TimeoutExpired as exc:
        raise FalhaAuditoria("espera da conexão esgotada") from exc
    except FileNotFoundError as exc:
        raise FalhaAuditoria("cliente SSH ausente") from exc
    return interpretar_sessao(
        endereco,
        instante,
        concluido.returncode,
        concluido.stdout or "",
        concluido.stderr or "",
    )


def interpretar_sessao(
    endereco: str,
    instante: datetime,
    returncode: int,
    stdout: str,
    stderr: str,
) -> Fatos:
    secoes = _secoes(stdout)
    if not secoes:
        raise FalhaAuditoria(classificar_stderr(stderr, returncode))
    falhas: dict[str, str] = {}
    valores: dict[str, object] = {}
    for nome in SECOES:
        if nome not in secoes:
            if nome != "hostname":
                falhas[nome] = "leitura falhou"
            valores[nome] = None
            continue
        rc, body = secoes[nome]
        motivo = classificar_leitura(rc, body)
        if motivo:
            if nome != "hostname":
                falhas[nome] = motivo
            valores[nome] = None
            continue
        try:
            valores[nome] = _PARSERS[nome](body)
        except (ValueError, IndexError, TypeError):
            if nome != "hostname":
                falhas[nome] = "saída da leitura ilegível"
            valores[nome] = None
    hostname = valores.get("hostname") or ""
    if not isinstance(hostname, str):
        hostname = ""
    return Fatos(
        endereco=endereco,
        hostname=hostname,
        coletado_em=instante,
        so=valores.get("os"),  # type: ignore[arg-type]
        kernel=valores.get("kernel"),  # type: ignore[arg-type]
        servicos=valores.get("units"),  # type: ignore[arg-type]
        swap=valores.get("swap"),  # type: ignore[arg-type]
        portas=valores.get("ports"),  # type: ignore[arg-type]
        chaves=valores.get("keys"),  # type: ignore[arg-type]
        login_de_root=valores.get("rootlogin"),  # type: ignore[arg-type]
        ntp=valores.get("ntp"),  # type: ignore[arg-type]
        falhas=falhas,
    )


def classificar_stderr(stderr: str, returncode: int) -> str:
    texto = stderr.lower()
    if "host key verification failed" in texto or "remote host identification has changed" in texto:
        return "chave de host rejeitada"
    if (
        "permission denied" in texto
        or "authentication failed" in texto
        or "too many authentication failures" in texto
    ):
        return "credencial recusada"
    if "connection refused" in texto:
        return "SSH indisponível"
    if "timed out" in texto or "timeout" in texto or returncode == 124:
        return "espera da conexão esgotada"
    if (
        "could not resolve" in texto
        or "name or service not known" in texto
        or "no route to host" in texto
        or "network is unreachable" in texto
        or "no such host" in texto
    ):
        return "endereço incorreto"
    return "não foi possível abrir a sessão SSH"


def classificar_leitura(rc: int, body: str) -> str | None:
    if rc == 0:
        return None
    texto = body.lower()
    if rc in (124, 137) or "timed out" in texto:
        return "tempo de leitura esgotado"
    if rc == 127 or "command not found" in texto:
        return "comando de leitura ausente no host"
    if rc == 126 or any(
        trecho in texto
        for trecho in ("permission denied", "must be root", "operation not permitted", "access denied")
    ):
        return "exige privilégio que o usuário da coleta não tem"
    return "saída da leitura ilegível"


def parse_hostname(body: str) -> str:
    for linha in body.splitlines():
        if linha.strip():
            return linha.strip()
    return ""


def parse_os(body: str) -> dict:
    dados: dict[str, str] = {}
    for linha in body.splitlines():
        if "=" not in linha or linha.startswith("#"):
            continue
        chave, valor = linha.split("=", 1)
        dados[chave.strip()] = valor.strip().strip('"').strip("'")
    distro = dados.get("ID", "").strip().lower()
    if not distro:
        raise ValueError("sem distribuição")
    token = ""
    versao = dados.get("VERSION", "")
    if versao.split():
        token = versao.split()[0]
    if not re.fullmatch(r"\d+(\.\d+)*", token or ""):
        token = dados.get("VERSION_ID", "").strip()
    if not token:
        raise ValueError("sem versão")
    return {"distribuicao": distro, "versao": token}


def parse_kernel(body: str) -> dict:
    linhas = [linha.strip() for linha in body.splitlines() if linha.strip()]
    if not linhas:
        raise ValueError("sem kernel")
    return {"versao": linhas[0]}


def parse_units(body: str) -> list[dict]:
    unidades = []
    for linha in body.splitlines():
        partes = linha.split()
        if len(partes) < 4:
            continue
        nome = partes[0]
        if nome.endswith(".service"):
            tipo = "service"
        elif nome.endswith(".socket"):
            tipo = "socket"
        else:
            continue
        estado = partes[2]
        if estado != "active":
            continue
        unidades.append({"nome": nome, "tipo": tipo, "estado": estado})
    return unidades


def parse_swap(body: str) -> dict:
    linhas = [linha for linha in body.splitlines() if linha.strip()]
    if not linhas:
        return {"habilitado": False, "tamanho": None}
    tamanhos = []
    for linha in linhas:
        partes = linha.split()
        if len(partes) < 3:
            raise ValueError("swap ilegível")
        tamanhos.append(partes[2])
    return {"habilitado": True, "tamanho": ", ".join(tamanhos)}


def parse_portas(body: str) -> list[dict]:
    portas = []
    for linha in body.splitlines():
        linha = linha.strip()
        if not linha:
            continue
        partes = linha.split()
        enderecos = []
        for parte in partes:
            if parte.startswith("users:"):
                break
            if ":" in parte:
                enderecos.append(parte)
        if not enderecos:
            raise ValueError("porta ilegível")
        bind, numero = _dividir_bind(enderecos[0])
        if numero is None:
            continue
        processo = ""
        achado = _PROCESSO.search(linha)
        if achado:
            processo = achado.group(1)
        portas.append({"porta": numero, "bind": bind, "processo": processo})
    return portas


def parse_chaves(body: str) -> list[dict]:
    chaves = []
    for linha in body.splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#"):
            continue
        partes = linha.split()
        indice = None
        for posicao, parte in enumerate(partes):
            if parte in _TIPOS_CHAVE or parte.startswith("ssh-") or parte.startswith("sk-") or parte.startswith("ecdsa-"):
                indice = posicao
                break
        if indice is None or indice + 1 >= len(partes):
            chaves.append({"identificacao": ""})
            continue
        comentario = " ".join(partes[indice + 2 :]) if indice + 2 < len(partes) else ""
        chaves.append({"identificacao": comentario})
    return chaves


def parse_rootlogin(body: str) -> str:
    for linha in body.splitlines():
        texto = linha.strip()
        if texto.lower().startswith("permitrootlogin "):
            return texto.split(None, 1)[1].strip().lower()
    raise ValueError("sem permitrootlogin")


def parse_ntp(body: str) -> dict:
    linhas = [linha.strip() for linha in body.splitlines() if linha.strip()]
    if not linhas or linhas[0].lower() not in {"yes", "no"}:
        raise ValueError("ntp ilegível")
    mecanismo = linhas[1] if len(linhas) > 1 and linhas[1] else None
    return {"sincronizado": linhas[0].lower() == "yes", "mecanismo": mecanismo}


def chave_legivel(caminho: str) -> bool:
    try:
        path = Path(caminho)
        if not path.is_file():
            return False
        with path.open("rb") as arquivo:
            arquivo.read(1)
        return True
    except OSError:
        return False


def _dividir_bind(token: str) -> tuple[str, int | None]:
    if token.startswith("["):
        fim = token.find("]")
        if fim < 0 or not token[fim + 1 :].startswith(":"):
            raise ValueError("bind ilegível")
        bind = token[1:fim]
        porta = token[fim + 2 :]
    else:
        bind, separador, porta = token.rpartition(":")
        if not separador:
            raise ValueError("bind ilegível")
    if "%" in bind:
        bind = bind.split("%", 1)[0]
    if porta == "*":
        return bind, None
    return bind, int(porta)


def _secoes(stdout: str) -> dict[str, tuple[int, str]]:
    achados = {}
    for match in _SECTION.finditer(stdout):
        achados[match.group("name")] = (int(match.group("rc")), match.group("body").strip("\n"))
    return achados


def _resolver_ssh(ambiente: Mapping[str, str]) -> str:
    caminho = ambiente.get("PATH", os.defpath)
    encontrado = shutil.which("ssh", path=caminho)
    if not encontrado:
        raise FalhaAuditoria("cliente SSH ausente")
    return encontrado


def _executar_padrao(argv: list[str], timeout: int) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        argv,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def _agora() -> datetime:
    return datetime.now(timezone.utc)


_PARSERS = {
    "hostname": parse_hostname,
    "os": parse_os,
    "kernel": parse_kernel,
    "units": parse_units,
    "swap": parse_swap,
    "ports": parse_portas,
    "keys": parse_chaves,
    "rootlogin": parse_rootlogin,
    "ntp": parse_ntp,
}
