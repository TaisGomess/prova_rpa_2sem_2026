from dataclasses import dataclass
import math
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv


SECRET_KEYS = {
    "PORTAL_SENHA",
    "API_ERP_TOKEN",
    "SMTP_SENHA",
}

TRUE_VALUES = {"true", "1", "sim", "yes"}
FALSE_VALUES = {"false", "0", "nao", "não", "no"}


def _ler_env(chave: str, padrao: str | None = None, *, obrigatoria: bool = False) -> str | None:
    bruto = os.getenv(chave)
    if bruto is None:
        if obrigatoria:
            raise ValueError(f"Variável obrigatória ausente: {chave}")
        return padrao
    limpo = bruto.strip()
    if limpo == "":
        if obrigatoria:
            raise ValueError(f"Variável obrigatória vazia: {chave}")
        return padrao
    return limpo


def _to_bool(chave: str, padrao: bool) -> bool:
    valor = _ler_env(chave)
    if valor is None:
        return padrao
    limpo = valor.lower()
    if limpo in TRUE_VALUES:
        return True
    if limpo in FALSE_VALUES:
        return False
    raise ValueError(f"Valor booleano inválido para {chave}: {valor!r}")


def _to_int(chave: str, padrao: int) -> int:
    valor = _ler_env(chave)
    if valor is None:
        return padrao
    try:
        return int(valor)
    except ValueError as exc:
        raise ValueError(f"Valor inteiro inválido para {chave}: {valor!r}") from exc


def _to_float(chave: str, padrao: float) -> float:
    valor = _ler_env(chave)
    if valor is None:
        return padrao
    normalizado = valor.replace(",", ".")
    try:
        numero = float(normalizado)
    except ValueError as exc:
        raise ValueError(f"Valor decimal inválido para {chave}: {valor!r}") from exc
    if not math.isfinite(numero):
        raise ValueError(f"Valor decimal não finito para {chave}: {valor!r}")
    return numero


def _validar_configuracao(
    max_retries: int,
    timeout_segundos: float,
    limite_alcada: float,
    limite_marketing: float,
    smtp_porta: int,
) -> None:
    if max_retries < 0:
        raise ValueError(f"MAX_RETRIES não pode ser negativo: {max_retries}")
    if timeout_segundos <= 0:
        raise ValueError(f"TIMEOUT_SEGUNDOS deve ser maior que zero: {timeout_segundos}")
    if limite_alcada < 0:
        raise ValueError(f"LIMITE_ALCADA não pode ser negativo: {limite_alcada}")
    if limite_marketing < 0:
        raise ValueError(f"LIMITE_MARKETING não pode ser negativo: {limite_marketing}")
    if not (1 <= smtp_porta <= 65535):
        raise ValueError(f"SMTP_PORTA deve estar entre 1 e 65535: {smtp_porta}")


def mascarar_segredo(chave: str, valor: Any) -> Any:
    if chave in SECRET_KEYS:
        return "****" if valor else ""
    return valor


@dataclass(frozen=True)
class ConfiguracaoRobo:
    BOT_NAME: str
    MAX_RETRIES: int
    TIMEOUT_SEGUNDOS: float
    MODO_PRODUCAO: bool
    LIMITE_ALCADA: float
    LIMITE_MARKETING: float
    PORTAL_URL: str
    PORTAL_USUARIO: str
    PORTAL_SENHA: str
    CATALOGO_URL: str
    API_COTACAO_URL: str
    API_ERP_URL: str
    API_ERP_TOKEN: str
    SMTP_HOST: str
    SMTP_PORTA: int
    SMTP_TLS: bool
    SMTP_USUARIO: str
    SMTP_SENHA: str
    EMAIL_REMETENTE: str
    EMAIL_DESTINATARIO: str
    PASTA_DADOS: Path
    RA_ALUNO: str

    def para_exibicao(self) -> list[tuple[str, Any, str]]:
        linhas: list[tuple[str, Any, str]] = []
        for chave, valor in self.__dict__.items():
            valor_exibido = mascarar_segredo(chave, valor)
            tipo_nome = type(valor).__name__
            linhas.append((chave, valor_exibido, tipo_nome))
        return linhas


def carregar_configuracao(env_path: Path | None = None) -> ConfiguracaoRobo:
    base_robo = Path(__file__).resolve().parent.parent
    caminho_env = env_path or (base_robo / ".env")
    if caminho_env.exists():
        load_dotenv(dotenv_path=caminho_env, override=False)

    pasta_dados_bruta = _ler_env("PASTA_DADOS", "../dados") or "../dados"
    pasta_dados_path = Path(pasta_dados_bruta)
    if not pasta_dados_path.is_absolute():
        pasta_dados_path = (base_robo / pasta_dados_path).resolve()

    max_retries = _to_int("MAX_RETRIES", 3)
    timeout_segundos = _to_float("TIMEOUT_SEGUNDOS", 30.0)
    modo_producao = _to_bool("MODO_PRODUCAO", False)
    limite_alcada = _to_float("LIMITE_ALCADA", 10000.0)
    limite_marketing = _to_float("LIMITE_MARKETING", 5000.0)
    smtp_porta = _to_int("SMTP_PORTA", 1025)
    smtp_tls = _to_bool("SMTP_TLS", False)

    _validar_configuracao(
        max_retries=max_retries,
        timeout_segundos=timeout_segundos,
        limite_alcada=limite_alcada,
        limite_marketing=limite_marketing,
        smtp_porta=smtp_porta,
    )

    return ConfiguracaoRobo(
        BOT_NAME=_ler_env("BOT_NAME", "robo-operacional") or "robo-operacional",
        MAX_RETRIES=max_retries,
        TIMEOUT_SEGUNDOS=timeout_segundos,
        MODO_PRODUCAO=modo_producao,
        LIMITE_ALCADA=limite_alcada,
        LIMITE_MARKETING=limite_marketing,
        PORTAL_URL=_ler_env("PORTAL_URL", "http://localhost:8000/portal/login.html")
        or "http://localhost:8000/portal/login.html",
        PORTAL_USUARIO=_ler_env("PORTAL_USUARIO", "") or "",
        PORTAL_SENHA=_ler_env("PORTAL_SENHA", "") or "",
        CATALOGO_URL=_ler_env("CATALOGO_URL", "http://localhost:8000/catalogo/")
        or "http://localhost:8000/catalogo/",
        API_COTACAO_URL=_ler_env("API_COTACAO_URL", "http://localhost:8000/api/cotacao")
        or "http://localhost:8000/api/cotacao",
        API_ERP_URL=_ler_env("API_ERP_URL", "http://localhost:8000/api/erp/lancamentos")
        or "http://localhost:8000/api/erp/lancamentos",
        API_ERP_TOKEN=_ler_env("API_ERP_TOKEN", "") or "",
        SMTP_HOST=_ler_env("SMTP_HOST", "localhost") or "localhost",
        SMTP_PORTA=smtp_porta,
        SMTP_TLS=smtp_tls,
        SMTP_USUARIO=_ler_env("SMTP_USUARIO", "") or "",
        SMTP_SENHA=_ler_env("SMTP_SENHA", "") or "",
        EMAIL_REMETENTE=_ler_env("EMAIL_REMETENTE", "") or "",
        EMAIL_DESTINATARIO=_ler_env("EMAIL_DESTINATARIO", "") or "",
        PASTA_DADOS=pasta_dados_path,
        RA_ALUNO=_ler_env("RA_ALUNO", "") or "",
    )