from pathlib import Path
import sys

from config import carregar_configuracao, mascarar_segredo
from modules.faturas import (
    gerar_relatorio_faturas_excel,
    ler_e_extrair_faturas,
    validar_registros_faturas,
)
from modules.lote import processar_lotes


def executar_comando_lote() -> int:
    cfg = carregar_configuracao()
    base_robo = Path(__file__).resolve().parent
    pasta_lotes = cfg.PASTA_DADOS / "lotes"
    caminho_fornecedores = cfg.PASTA_DADOS / "fornecedores.xlsx"
    caminho_csv = (base_robo / "saida/lote_resultado.csv").resolve()

    registros, caminho_gerado = processar_lotes(
        pasta_lotes=pasta_lotes,
        caminho_saida_csv=caminho_csv,
        caminho_fornecedores=caminho_fornecedores,
        limite_alcada=cfg.LIMITE_ALCADA,
        limite_marketing=cfg.LIMITE_MARKETING,
    )
    total_aprovados = sum(1 for r in registros if r.get("status") == "APROVADO")
    total_auditoria = sum(1 for r in registros if r.get("status") == "AUDITORIA")
    total_rejeitados = sum(1 for r in registros if r.get("status") == "REJEITADO_CADASTRO")
    total_erros = sum(1 for r in registros if r.get("status") == "ERRO_CRITICO")
    total_nao_proc = sum(1 for r in registros if r.get("status") == "NAO_PROCESSADO")

    print("\n=== Resumo - Processamento de Lote ===")
    print(f"Total de linhas no resultado: {len(registros)}")
    print(f"APROVADO: {total_aprovados}")
    print(f"AUDITORIA: {total_auditoria}")
    print(f"REJEITADO_CADASTRO: {total_rejeitados}")
    print(f"ERRO_CRITICO: {total_erros}")
    print(f"NAO_PROCESSADO: {total_nao_proc}")
    print(f"CSV gerado em: {caminho_gerado}")
    return 0


def executar_comando_faturas() -> int:
    cfg = carregar_configuracao()
    base_robo = Path(__file__).resolve().parent
    pasta_faturas = cfg.PASTA_DADOS / "faturas"
    caminho_saida = (base_robo / "saida" / "relatorio_faturas.xlsx").resolve()

    registros = ler_e_extrair_faturas(pasta_faturas)
    registros_validados = validar_registros_faturas(registros)
    gerar_relatorio_faturas_excel(registros_validados, caminho_saida)

    print(f"Faturas processadas: {len(registros_validados)}")
    print(f"Relatório gerado em: {caminho_saida}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) == 1:
        comando = args[0].strip().lower()
        if comando == "lote":
            return executar_comando_lote()
        if comando == "faturas":
            return executar_comando_faturas()

    print("Uso: python main.py [lote|faturas]", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())