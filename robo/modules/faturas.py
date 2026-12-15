from datetime import datetime
import math
from pathlib import Path
import re
from typing import Any

import pandas as pd
from pypdf import PdfReader


REGEX_NUMERO_NF = re.compile(
    r"(?:"
    r"\bNF-\d{4}-\d{4,6}\b"
    r"|\bNF[ \t]+\d{4,6}\b"
    r"|(?:n[úu]mero|n[ºo]\.?)[ \t]*[:#-]?[ \t]*((?=[A-Za-z0-9-]*\d)[A-Za-z0-9-]+)"
    r"|\bdoc(?:ument)?\.?(?:[ \t]+(?:no\.?|number|#)[ \t]*[:#-]?[ \t]*|[ \t]*[:#-][ \t]*|[ \t]+)((?=[A-Za-z0-9-]*\d)[A-Za-z0-9-]+)"
    r"|\binvoice[ \t]*(?:number|no\.?|#)[ \t]*[:#-]?[ \t]*((?=[A-Za-z0-9-]*\d)[A-Za-z0-9-]+)"
    r")",
    re.IGNORECASE,
)

_ROTULOS_PROIBIDOS_NF = {
    "DOC",
    "DOCUMENT",
    "NO",
    "NUMBER",
    "INVOICE",
    "NUMERO",
    "NÚMERO",
    "DE",
    "DA",
    "DO",
}

REGEX_NUMERO_VALIDO = re.compile(
    r"^(?:NF-\d{4}-\d{4,6}|(?:INV-)?\d{4}-\d{4,6}|[A-Z]{2,}-\d{3,}-\d{3,})$",
    re.IGNORECASE,
)

REGEX_CNPJ_MASCARA = re.compile(r"\b\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}\b")
REGEX_DIGITOS_14 = re.compile(r"(?<!\d)(\d{14})(?!\d)")
REGEX_NIF_9 = re.compile(r"(?<!\d)(\d{9})(?!\d)")

REGEX_DOC_ROTULADO = re.compile(
    r"(?:cnpj|supplier\s*id|tax\s*id|nif)\s*[:#-]?\s*([0-9./-]{9,18})",
    re.IGNORECASE,
)

REGEX_DATA_QUALQUER = re.compile(r"\b(?:\d{2}/\d{2}/\d{4}|\d{4}-\d{2}-\d{2})\b")
REGEX_EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")

REGEX_FORNECEDOR = re.compile(
    r"(?:fornecedor|supplier|from)\s*[:\-]?\s*([^\r\n|;]+?)(?=\s*(?:\bcnpj\b|\bnif\b|\btax\s*id\b|\bsupplier\s*id\b|\bemail\b|\be-mail\b|\btel(?:efone)?\b|\bfone\b|\bcep\b|\bendere[cç]o\b|\bdata\b|\bemiss[aã]o\b|\bvencimento\b|\btotal\b|$))",
    re.IGNORECASE,
)

_PADRAO_NUMERO_VALOR = r"(?:\d{1,3}(?:[.,]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?)"

REGEX_TOTAL_LABEL = re.compile(
    rf"(?:valor\s+total|total\s+a\s+pagar|total\s+geral|total)\s*[:\-]?\s*(?:(R\$|USD|EUR|\$)\s*)?({_PADRAO_NUMERO_VALOR})",
    re.IGNORECASE,
)
REGEX_MOEDA_VALOR = re.compile(
    rf"(?:(R\$|USD|EUR|\$)\s*)({_PADRAO_NUMERO_VALOR})",
    re.IGNORECASE,
)
REGEX_MOEDA_EXPLÍCITA = re.compile(r"\b(BRL|USD|EUR)\b|R\$", re.IGNORECASE)

REGEX_EMISSAO = re.compile(
    rf"(?:emiss[aã]o|data\s+de\s+emiss[aã]o|issue\s+date|issue)\s*[:\-]?\s*({REGEX_DATA_QUALQUER.pattern})",
    re.IGNORECASE,
)
REGEX_VENCIMENTO = re.compile(
    rf"(?:vencimento|data\s+de\s+vencimento|due\s+date|due)\s*[:\-]?\s*({REGEX_DATA_QUALQUER.pattern})",
    re.IGNORECASE,
)

_CONTEXTO_NAO_FISCAL = re.compile(
    r"\b(?:tel(?:efone)?|fone|cel(?:ular)?|whatsapp|cep|pedido|ordem|po|protocolo|conta|ag[eê]ncia|codigo|c[oó]digo|id)\b",
    re.IGNORECASE,
)


def ler_texto_pdf(caminho_pdf: Path) -> tuple[str | None, str | None]:
    """Lê o texto de um PDF com pypdf. Retorna (texto, erro)."""
    try:
        leitor = PdfReader(str(caminho_pdf))
        if leitor.is_encrypted:
            try:
                leitor.decrypt("")
            except Exception:
                return None, "ARQUIVO_ILEGIVEL"

        partes_texto: list[str] = []
        for pagina in leitor.pages:
            extraido = pagina.extract_text() or ""
            if extraido.strip():
                partes_texto.append(extraido)

        texto_completo = "\n".join(partes_texto).strip()
        if not texto_completo:
            return None, "ARQUIVO_ILEGIVEL"
        return texto_completo, None
    except Exception:
        return None, "ARQUIVO_ILEGIVEL"


def _extrair_numero_fatura(texto: str) -> str | None:
    match = REGEX_NUMERO_NF.search(texto)
    if not match:
        return None

    candidato = next((g for g in match.groups() if g), None) or match.group(0)
    identificador = re.sub(r"\s+", "", candidato).upper()

    if not identificador or identificador in _ROTULOS_PROIBIDOS_NF:
        return None

    if re.fullmatch(r"NF\d{4,6}", identificador):
        return f"NF-{identificador[2:]}"

    return identificador


def _extrair_fornecedor(texto: str) -> str | None:
    match = REGEX_FORNECEDOR.search(texto)
    if not match:
        return None
    nome = re.sub(r"\s+", " ", match.group(1)).strip(" \t\r\n-:,;")
    return nome or None


def _eh_contexto_nao_fiscal(texto: str, inicio: int, fim: int) -> bool:
    trecho_antes = texto[max(0, inicio - 25) : inicio]
    trecho_depois = texto[fim : min(len(texto), fim + 15)]
    if re.search(r"(?:\+\d{1,3}|\(\d{2,3}\)|0800)\s*$", trecho_antes):
        return True
    return bool(_CONTEXTO_NAO_FISCAL.search(f"{trecho_antes} {trecho_depois}"))


def _extrair_documento(texto: str) -> str | None:
    for match in REGEX_DOC_ROTULADO.finditer(texto):
        candidato_bruto = match.group(1).strip()
        cnpj_mascarado = REGEX_CNPJ_MASCARA.search(candidato_bruto)
        if cnpj_mascarado:
            return cnpj_mascarado.group(0)

        somente_digitos = re.sub(r"\D", "", candidato_bruto)
        if len(somente_digitos) in {9, 14}:
            return somente_digitos

    match_cnpj = REGEX_CNPJ_MASCARA.search(texto)
    if match_cnpj:
        return match_cnpj.group(0)

    for match_14 in REGEX_DIGITOS_14.finditer(texto):
        inicio, fim = match_14.span()
        if not _eh_contexto_nao_fiscal(texto, inicio, fim):
            return match_14.group(1)

    for match_9 in REGEX_NIF_9.finditer(texto):
        inicio, fim = match_9.span()
        if not _eh_contexto_nao_fiscal(texto, inicio, fim):
            return match_9.group(1)

    return None


def normalizar_e_validar_data(data_str: str | None) -> str | None:
    """Valida data real em dd/mm/aaaa ou aaaa-mm-dd e retorna sempre dd/mm/aaaa."""
    if not data_str:
        return None
    limpa = data_str.strip()

    for formato in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(limpa, formato)
            return dt.strftime("%d/%m/%Y")
        except ValueError:
            continue

    return None


def _extrair_datas(texto: str) -> tuple[str | None, str | None]:
    emissao_match = REGEX_EMISSAO.search(texto)
    vencimento_match = REGEX_VENCIMENTO.search(texto)

    emissao_bruta = emissao_match.group(1) if emissao_match else None
    vencimento_bruta = vencimento_match.group(1) if vencimento_match else None

    if not emissao_bruta or not vencimento_bruta:
        datas_na_ordem = [m.group(0) for m in REGEX_DATA_QUALQUER.finditer(texto)]
        if not emissao_bruta and len(datas_na_ordem) >= 1:
            emissao_bruta = datas_na_ordem[0]
        if not vencimento_bruta and len(datas_na_ordem) >= 2:
            vencimento_bruta = datas_na_ordem[1]

    return normalizar_e_validar_data(emissao_bruta), normalizar_e_validar_data(vencimento_bruta)


def _normalizar_simbolo_moeda(simbolo: str | None) -> str | None:
    if not simbolo:
        return None
    limpo = simbolo.strip().upper()
    if limpo in {"R$", "BRL"}:
        return "BRL"
    if limpo in {"USD", "$"}:
        return "USD"
    if limpo == "EUR":
        return "EUR"
    return limpo


def _extrair_valor_e_moeda(texto: str) -> tuple[str | None, str | None]:
    matches_total = list(REGEX_TOTAL_LABEL.finditer(texto))
    if matches_total:
        escolhido = matches_total[-1]
        moeda = _normalizar_simbolo_moeda(escolhido.group(1))
        valor_bruto = escolhido.group(2).strip()
        if not moeda:
            match_moeda = REGEX_MOEDA_EXPLÍCITA.search(texto)
            moeda = _normalizar_simbolo_moeda(match_moeda.group(0)) if match_moeda else None
        return valor_bruto, moeda

    matches_moeda_valor = list(REGEX_MOEDA_VALOR.finditer(texto))
    if matches_moeda_valor:
        escolhido = matches_moeda_valor[-1]
        moeda = _normalizar_simbolo_moeda(escolhido.group(1))
        valor_bruto = escolhido.group(2).strip()
        return valor_bruto, moeda

    return None, None


def converter_valor_numerico(valor_bruto: str | None) -> float | None:
    """Converte valor monetário em texto para float positivo finito, ou None se inválido."""
    if not valor_bruto:
        return None

    texto = re.sub(r"(?:R\$|USD|EUR|\$)", "", str(valor_bruto), flags=re.IGNORECASE).strip()
    if not texto:
        return None

    if "," in texto and "." in texto:
        if texto.rfind(",") > texto.rfind("."):
            normalizado = texto.replace(".", "").replace(",", ".")
        else:
            normalizado = texto.replace(",", "")
    elif "," in texto:
        partes = texto.split(",")
        if len(partes) == 2 and len(partes[1]) <= 2:
            normalizado = f"{partes[0].replace('.', '')}.{partes[1]}"
        else:
            normalizado = texto.replace(",", "")
    else:
        partes = texto.split(".")
        if len(partes) == 2 and len(partes[1]) <= 2:
            normalizado = texto
        elif len(partes) > 2:
            normalizado = "".join(partes)
        else:
            normalizado = texto

    try:
        numero = float(normalizado)
    except ValueError:
        return None

    if not math.isfinite(numero) or numero <= 0:
        return None
    return round(numero, 2)


def _numero_fatura_suspeito(numero: str | None) -> bool:
    if not numero:
        return False
    limpo = numero.strip()
    if not re.search(r"\d", limpo):
        return True
    if not REGEX_NUMERO_VALIDO.fullmatch(limpo):
        return True
    return False


def _exige_moeda_explicita(dados: dict[str, Any]) -> bool:
    documento = str(dados.get("documento") or "").strip()
    digitos_doc = re.sub(r"\D", "", documento)
    valor_bruto = str(dados.get("valor_bruto") or "")
    if len(digitos_doc) == 9:
        return True
    if re.search(r"\b(?:USD|EUR|BRL)\b|R\$|\$", valor_bruto, flags=re.IGNORECASE):
        return True
    return False


def extrair_campos_fatura(texto: str, nome_arquivo: str) -> dict[str, Any]:
    """Extrai campos de uma fatura a partir do texto do PDF."""
    emissao, vencimento = _extrair_datas(texto)
    valor_bruto, moeda = _extrair_valor_e_moeda(texto)
    match_email = REGEX_EMAIL.search(texto)

    return {
        "arquivo": nome_arquivo,
        "numero": _extrair_numero_fatura(texto),
        "fornecedor": _extrair_fornecedor(texto),
        "documento": _extrair_documento(texto),
        "emissao": emissao,
        "vencimento": vencimento,
        "valor_bruto": valor_bruto,
        "moeda": moeda,
        "email_contato": match_email.group(0).strip() if match_email else None,
        "texto_bruto": texto,
    }


def validar_fatura(registro: dict[str, Any]) -> dict[str, Any]:
    """Valida um registro extraído e classifica como OK, PENDENCIA ou ERRO_LEITURA."""
    arquivo = registro.get("arquivo", "")
    status_leitura = registro.get("status_leitura")
    dados = registro.get("dados") or {}

    if status_leitura == "ERRO_LEITURA" or not dados:
        motivo = registro.get("motivo") or "ARQUIVO_ILEGIVEL"
        return {
            "arquivo": arquivo,
            "numero": dados.get("numero"),
            "fornecedor": dados.get("fornecedor"),
            "documento": dados.get("documento"),
            "emissao": dados.get("emissao"),
            "vencimento": dados.get("vencimento"),
            "valor_bruto": dados.get("valor_bruto"),
            "moeda": dados.get("moeda"),
            "email_contato": dados.get("email_contato"),
            "status": "ERRO_LEITURA",
            "motivo_pendencia": motivo,
        }

    motivos: list[str] = []

    numero = (dados.get("numero") or "").strip() or None
    if not numero:
        motivos.append("CAMPO_AUSENTE:numero")
    elif _numero_fatura_suspeito(numero):
        motivos.append(f"NUMERO_SUSPEITO:{numero}")

    fornecedor = (dados.get("fornecedor") or "").strip() or None
    if not fornecedor:
        motivos.append("CAMPO_AUSENTE:fornecedor")

    documento = (dados.get("documento") or "").strip() or None
    if not documento:
        motivos.append("CAMPO_AUSENTE:documento")

    emissao = normalizar_e_validar_data(dados.get("emissao"))
    if not emissao:
        motivos.append("CAMPO_AUSENTE:emissao")

    vencimento = normalizar_e_validar_data(dados.get("vencimento"))
    if not vencimento:
        motivos.append("CAMPO_AUSENTE:vencimento")

    valor_bruto = (dados.get("valor_bruto") or "").strip() or None
    valor_numerico = converter_valor_numerico(valor_bruto)
    if not valor_bruto or valor_numerico is None:
        motivos.append("CAMPO_AUSENTE:valor_bruto")

    moeda = (dados.get("moeda") or "").strip().upper() or None
    if not moeda and _exige_moeda_explicita(dados):
        motivos.append("CAMPO_AUSENTE:moeda")

    email_contato = (dados.get("email_contato") or "").strip() or None

    status = "OK" if not motivos else "PENDENCIA"
    motivo_pendencia = " | ".join(motivos) if motivos else ""

    return {
        "arquivo": arquivo,
        "numero": numero,
        "fornecedor": fornecedor,
        "documento": documento,
        "emissao": emissao,
        "vencimento": vencimento,
        "valor_bruto": valor_bruto,
        "moeda": moeda,
        "email_contato": email_contato,
        "status": status,
        "motivo_pendencia": motivo_pendencia,
    }


def ler_e_extrair_faturas(pasta_faturas: Path, limite: int | None = None) -> list[dict[str, Any]]:
    """Percorre os PDFs da pasta e retorna a lista de registros extraídos ou pendentes de leitura."""
    if not pasta_faturas.exists() or not pasta_faturas.is_dir():
        return []

    arquivos = sorted(pasta_faturas.glob("*.pdf"))
    if limite is not None:
        arquivos = arquivos[:limite]

    resultados: list[dict[str, Any]] = []
    for caminho_pdf in arquivos:
        texto, erro_leitura = ler_texto_pdf(caminho_pdf)
        if erro_leitura or texto is None:
            resultados.append(
                {
                    "arquivo": caminho_pdf.name,
                    "status_leitura": "ERRO_LEITURA",
                    "motivo": erro_leitura or "ARQUIVO_ILEGIVEL",
                    "dados": None,
                }
            )
            continue

        dados = extrair_campos_fatura(texto, caminho_pdf.name)
        resultados.append(
            {
                "arquivo": caminho_pdf.name,
                "status_leitura": "OK",
                "motivo": None,
                "dados": dados,
            }
        )

    return resultados


def validar_registros_faturas(registros: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Aplica validar_fatura a uma lista de registros lidos/extraídos."""
    return [validar_fatura(registro) for registro in registros]


def gerar_relatorio_faturas_excel(
    registros_validados: list[dict[str, Any]],
    caminho_saida: Path,
) -> Path:
    """Gera planilha Excel com pandas e openpyxl contendo sucessos, pendências e erros."""
    colunas = [
        "Arquivo",
        "Número da fatura",
        "Fornecedor",
        "Documento",
        "Emissão",
        "Vencimento",
        "Valor bruto",
        "Moeda",
        "E-mail",
        "Status",
        "Motivo da pendência",
    ]

    linhas: list[dict[str, Any]] = []
    for item in registros_validados:
        linhas.append(
            {
                "Arquivo": item.get("arquivo") or "",
                "Número da fatura": item.get("numero") or "",
                "Fornecedor": item.get("fornecedor") or "",
                "Documento": item.get("documento") or "",
                "Emissão": item.get("emissao") or "",
                "Vencimento": item.get("vencimento") or "",
                "Valor bruto": item.get("valor_bruto") or "",
                "Moeda": item.get("moeda") or "",
                "E-mail": item.get("email_contato") or "",
                "Status": item.get("status") or "",
                "Motivo da pendência": item.get("motivo_pendencia") or "",
            }
        )

    df = pd.DataFrame(linhas, columns=colunas)
    caminho_saida.parent.mkdir(parents=True, exist_ok=True)

    with pd.ExcelWriter(caminho_saida, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="faturas", index=False)

    return caminho_saida