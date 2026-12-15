from __future__ import annotations

import csv
from datetime import datetime
import math
from pathlib import Path
import re
from typing import Any

import pandas as pd


COLUNAS_LOTE_CSV = [
    "lote",
    "id_pagamento",
    "cnpj",
    "valor",
    "vencimento",
    "status",
]


def normalizar_valor(valor: Any) -> float | None:
    """Converte valores numéricos ou em texto (BR/US) para float finito ou None."""
    if valor is None or isinstance(valor, bool):
        return None

    if isinstance(valor, (int, float)):
        numero = float(valor)
        return round(numero, 2) if math.isfinite(numero) else None

    texto = str(valor).strip()
    if not texto:
        return None

    limpo = re.sub(r"(?:R\$|USD|EUR|\$|\s)", "", texto, flags=re.IGNORECASE)
    if not limpo:
        return None

    if "," in limpo and "." in limpo:
        if limpo.rfind(",") > limpo.rfind("."):
            normalizado = limpo.replace(".", "").replace(",", ".")
        else:
            normalizado = limpo.replace(",", "")
    elif "," in limpo:
        partes = limpo.split(",")
        if len(partes) == 2 and len(partes[1]) <= 2:
            normalizado = f"{partes[0].replace('.', '')}.{partes[1]}"
        else:
            normalizado = limpo.replace(",", "")
    else:
        partes = limpo.split(".")
        if len(partes) == 2 and len(partes[1]) <= 2:
            normalizado = limpo
        elif len(partes) > 2:
            normalizado = "".join(partes)
        else:
            normalizado = limpo

    try:
        numero = float(normalizado)
    except ValueError:
        return None

    if not math.isfinite(numero):
        return None
    return round(numero, 2)


def _calcular_dv_cnpj(base_digitos: str, pesos: list[int]) -> str:
    soma = sum(int(d) * p for d, p in zip(base_digitos, pesos))
    resto = soma % 11
    dv = 0 if resto < 2 else 11 - resto
    return str(dv)


def validar_digitos_cnpj(digitos: str) -> bool:
    """Valida os dois dígitos verificadores de um CNPJ com 14 dígitos."""
    if len(digitos) != 14 or not digitos.isdigit():
        return False
    if len(set(digitos)) == 1:
        return False

    pesos_dv1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    pesos_dv2 = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]

    dv1 = _calcular_dv_cnpj(digitos[:12], pesos_dv1)
    if digitos[12] != dv1:
        return False

    dv2 = _calcular_dv_cnpj(digitos[:13], pesos_dv2)
    return digitos[13] == dv2


def normalizar_cnpj(cnpj: Any) -> str | None:
    """Retorna CNPJ com 14 dígitos válidos (incluindo DVs) ou None se inválido."""
    if cnpj is None:
        return None
    digitos = re.sub(r"\D", "", str(cnpj))
    if not validar_digitos_cnpj(digitos):
        return None
    return digitos


def normalizar_data(data_valor: Any) -> str | None:
    """Valida data e retorna no formato padrão dd/mm/aaaa, ou None se inválida."""
    if data_valor is None:
        return None

    if isinstance(data_valor, datetime):
        return data_valor.strftime("%d/%m/%Y")

    texto = str(data_valor).strip()
    if not texto:
        return None

    formatos = ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%Y/%m/%d")
    for fmt in formatos:
        try:
            dt = datetime.strptime(texto, fmt)
            return dt.strftime("%d/%m/%Y")
        except ValueError:
            continue

    return None


def carregar_fornecedores(caminho_fornecedores: Path) -> dict[str, dict[str, Any]]:
    """Carrega fornecedores.xlsx indexado por CNPJ normalizado (14 dígitos)."""
    if not caminho_fornecedores.exists():
        return {}

    df = pd.read_excel(caminho_fornecedores, engine="openpyxl")
    if df.empty:
        return {}

    mapa_colunas = {str(col).strip().lower(): col for col in df.columns}
    col_cnpj = next(
        (mapa_colunas[c] for c in ("cnpj", "cnpj_fornecedor", "documento") if c in mapa_colunas),
        None,
    )
    if col_cnpj is None:
        return {}

    col_categoria = next(
        (mapa_colunas[c] for c in ("categoria", "segmento", "area", "tipo") if c in mapa_colunas),
        None,
    )
    col_status = next(
        (mapa_colunas[c] for c in ("status", "situacao", "situação", "ativo") if c in mapa_colunas),
        None,
    )
    col_nome = next(
        (
            mapa_colunas[c]
            for c in ("fornecedor", "razao_social", "razão_social", "nome")
            if c in mapa_colunas
        ),
        None,
    )

    fornecedores: dict[str, dict[str, Any]] = {}
    for _, row in df.iterrows():
        cnpj_limpo = normalizar_cnpj(row.get(col_cnpj))
        if not cnpj_limpo:
            continue

        categoria = str(row.get(col_categoria) or "").strip().lower() if col_categoria else ""
        status_cad = str(row.get(col_status) or "").strip().lower() if col_status else "ativo"
        nome = str(row.get(col_nome) or "").strip() if col_nome else ""

        fornecedores[cnpj_limpo] = {
            "cnpj": cnpj_limpo,
            "nome": nome,
            "categoria": categoria,
            "status": status_cad,
        }

    return fornecedores


def _ler_linhas_arquivo_lote(caminho_arquivo: Path) -> list[dict[str, Any]]:
    """Lê linhas de CSV ou TXT de lote preservando os campos reais do enunciado."""
    sufixo = caminho_arquivo.suffix.lower()
    if sufixo == ".csv":
        with caminho_arquivo.open("r", encoding="utf-8-sig", newline="") as fp:
            amostra = fp.read(2048)
            fp.seek(0)
            try:
                dialect = csv.Sniffer().sniff(amostra, delimiters=";,|\t")
            except csv.Error:
                dialect = csv.excel
            reader = csv.DictReader(fp, dialect=dialect)
            if reader.fieldnames:
                linhas: list[dict[str, Any]] = []
                for idx, row in enumerate(reader, start=2):
                    normalizada = {
                        (k or "").strip().lower(): (v.strip() if isinstance(v, str) else v)
                        for k, v in row.items()
                    }
                    linhas.append({"linha": idx, "raw": normalizada})
                return linhas

    linhas_texto: list[dict[str, Any]] = []
    with caminho_arquivo.open("r", encoding="utf-8-sig") as fp:
        for idx, linha_str in enumerate(fp, start=1):
            conteudo = linha_str.strip()
            if not conteudo:
                continue
            partes = [p.strip() for p in re.split(r"[;|\t]", conteudo)]
            if len(partes) >= 4:
                linhas_texto.append(
                    {
                        "linha": idx,
                        "raw": {
                            "id_pagamento": partes[0],
                            "cnpj_fornecedor": partes[1],
                            "valor": partes[2],
                            "vencimento": partes[3],
                        },
                    }
                )
            elif len(partes) == 3:
                linhas_texto.append(
                    {
                        "linha": idx,
                        "raw": {
                            "cnpj_fornecedor": partes[0],
                            "vencimento": partes[1],
                            "valor": partes[2],
                        },
                    }
                )
            else:
                linhas_texto.append(
                    {
                        "linha": idx,
                        "raw": {"texto": conteudo},
                    }
                )
    return linhas_texto


def _extrair_campo(dados: dict[str, Any], chaves: tuple[str, ...]) -> Any:
    for chave in chaves:
        if chave in dados and dados[chave] not in (None, ""):
            return dados[chave]
    return None


def _avaliar_alcada(
    valor_norm: float,
    fornecedor: dict[str, Any] | None,
    limite_alcada: float,
    limite_marketing: float,
) -> str:
    """Classifica como AUDITORIA ou APROVADO conforme categoria e limites."""
    categoria = str((fornecedor or {}).get("categoria") or "").lower()
    eh_marketing = "marketing" in categoria or "mkt" in categoria

    if eh_marketing and valor_norm > limite_marketing:
        return "AUDITORIA"
    if valor_norm > limite_alcada:
        return "AUDITORIA"
    return "APROVADO"


def processar_arquivo_lote(
    caminho_arquivo: Path,
    fornecedores: dict[str, dict[str, Any]] | None = None,
    limite_alcada: float = 10000.0,
    limite_marketing: float = 5000.0,
) -> list[dict[str, Any]]:
    """Processa um arquivo de lote aplicando regras em ordem com ERRO_CRITICO + break."""
    catalogo = fornecedores or {}
    resultados: list[dict[str, Any]] = []
    nome_lote = caminho_arquivo.stem

    try:
        registros = _ler_linhas_arquivo_lote(caminho_arquivo)
    except Exception:
        return [
            {
                "lote": nome_lote,
                "id_pagamento": "",
                "cnpj": "",
                "valor": "",
                "vencimento": "",
                "status": "ERRO_CRITICO",
            }
        ]

    erro_critico_ocorreu = False

    for item in registros:
        dados = item.get("raw") or {}

        if not any(v not in (None, "") for v in dados.values()):
            continue

        primeiro_valor = str(next((v for v in dados.values() if v not in (None, "")), "")).strip()
        if primeiro_valor.startswith("#"):
            continue

        id_pagamento = str(
            _extrair_campo(dados, ("id_pagamento", "pagamento_id", "id", "codigo")) or ""
        ).strip()
        cnpj_bruto = _extrair_campo(dados, ("cnpj_fornecedor", "cnpj", "documento", "doc"))
        valor_bruto = _extrair_campo(dados, ("valor", "valor_bruto", "vlr", "total"))
        vencimento_bruto = _extrair_campo(
            dados, ("vencimento", "data_vencimento", "dt_vencimento", "data")
        )

        cnpj_norm = normalizar_cnpj(cnpj_bruto) or re.sub(r"\D", "", str(cnpj_bruto or ""))
        vencimento_norm = normalizar_data(vencimento_bruto) or str(vencimento_bruto or "").strip()
        valor_norm = normalizar_valor(valor_bruto)

        if erro_critico_ocorreu:
            resultados.append(
                {
                    "lote": nome_lote,
                    "id_pagamento": id_pagamento,
                    "cnpj": cnpj_norm,
                    "valor": f"{valor_norm:.2f}" if valor_norm is not None else str(valor_bruto or ""),
                    "vencimento": vencimento_norm,
                    "status": "NAO_PROCESSADO",
                }
            )
            continue

        # 1. Valor inválido ou menor/igual a zero -> ERRO_CRITICO e break do processamento do lote
        if valor_norm is None or valor_norm <= 0:
            resultados.append(
                {
                    "lote": nome_lote,
                    "id_pagamento": id_pagamento,
                    "cnpj": cnpj_norm,
                    "valor": f"{valor_norm:.2f}" if valor_norm is not None else str(valor_bruto or ""),
                    "vencimento": vencimento_norm,
                    "status": "ERRO_CRITICO",
                }
            )
            erro_critico_ocorreu = True
            break

        # 2. Validação completa de CNPJ e consulta a fornecedores.xlsx
        cnpj_valido = normalizar_cnpj(cnpj_bruto)
        fornecedor = catalogo.get(cnpj_valido) if cnpj_valido else None
        status_fornecedor = str((fornecedor or {}).get("status") or "").lower()

        if not cnpj_valido or not fornecedor or status_fornecedor in {"inativo", "bloqueado", "rejeitado"}:
            resultados.append(
                {
                    "lote": nome_lote,
                    "id_pagamento": id_pagamento,
                    "cnpj": cnpj_norm,
                    "valor": f"{valor_norm:.2f}",
                    "vencimento": vencimento_norm,
                    "status": "REJEITADO_CADASTRO",
                }
            )
            continue

        # 3. Avaliação de alçadas (LIMITE_ALCADA e LIMITE_MARKETING)
        status_final = _avaliar_alcada(
            valor_norm=valor_norm,
            fornecedor=fornecedor,
            limite_alcada=limite_alcada,
            limite_marketing=limite_marketing,
        )
        resultados.append(
            {
                "lote": nome_lote,
                "id_pagamento": id_pagamento,
                "cnpj": cnpj_valido,
                "valor": f"{valor_norm:.2f}",
                "vencimento": vencimento_norm,
                "status": status_final,
            }
        )

    # Se houve break por ERRO_CRITICO, marca as linhas restantes do arquivo como NAO_PROCESSADO
    if erro_critico_ocorreu:
        indice_atual = next(
            (i for i, r in enumerate(registros) if r is item),
            len(registros) - 1,
        )
        for restante in registros[indice_atual + 1 :]:
            d_rest = restante.get("raw") or {}
            if not any(v not in (None, "") for v in d_rest.values()):
                continue
            p_val = str(next((v for v in d_rest.values() if v not in (None, "")), "")).strip()
            if p_val.startswith("#"):
                continue

            id_rest = str(
                _extrair_campo(d_rest, ("id_pagamento", "pagamento_id", "id", "codigo")) or ""
            ).strip()
            cnpj_rest_bruto = _extrair_campo(d_rest, ("cnpj_fornecedor", "cnpj", "documento", "doc"))
            cnpj_rest = normalizar_cnpj(cnpj_rest_bruto) or re.sub(
                r"\D", "", str(cnpj_rest_bruto or "")
            )
            val_rest_bruto = _extrair_campo(d_rest, ("valor", "valor_bruto", "vlr", "total"))
            val_rest_norm = normalizar_valor(val_rest_bruto)
            venc_rest_bruto = _extrair_campo(
                d_rest, ("vencimento", "data_vencimento", "dt_vencimento", "data")
            )
            venc_rest = normalizar_data(venc_rest_bruto) or str(venc_rest_bruto or "").strip()

            resultados.append(
                {
                    "lote": nome_lote,
                    "id_pagamento": id_rest,
                    "cnpj": cnpj_rest,
                    "valor": (
                        f"{val_rest_norm:.2f}"
                        if val_rest_norm is not None
                        else str(val_rest_bruto or "")
                    ),
                    "vencimento": venc_rest,
                    "status": "NAO_PROCESSADO",
                }
            )

    return resultados


def processar_lotes(
    pasta_lotes: Path,
    caminho_saida_csv: Path,
    caminho_fornecedores: Path | None = None,
    limite_alcada: float = 10000.0,
    limite_marketing: float = 5000.0,
) -> tuple[list[dict[str, Any]], Path]:
    """Percorre arquivos de lote, aplica regras de cadastro/alçada e grava lote_resultado.csv."""
    fornecedores_path = caminho_fornecedores or (pasta_lotes.parent / "fornecedores.xlsx")
    fornecedores = carregar_fornecedores(fornecedores_path)
    registros_finais: list[dict[str, Any]] = []

    if pasta_lotes.exists() and pasta_lotes.is_dir():
        arquivos = sorted(
            p
            for p in pasta_lotes.iterdir()
            if p.is_file() and p.suffix.lower() in {".csv", ".txt", ".dat"}
        )
        for arquivo in arquivos:
            registros_finais.extend(
                processar_arquivo_lote(
                    caminho_arquivo=arquivo,
                    fornecedores=fornecedores,
                    limite_alcada=limite_alcada,
                    limite_marketing=limite_marketing,
                )
            )

    caminho_saida_csv.parent.mkdir(parents=True, exist_ok=True)
    with caminho_saida_csv.open("w", encoding="utf-8-sig", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=COLUNAS_LOTE_CSV)
        writer.writeheader()
        for linha in registros_finais:
            writer.writerow({col: linha.get(col, "") for col in COLUNAS_LOTE_CSV})

    return registros_finais, caminho_saida_csv