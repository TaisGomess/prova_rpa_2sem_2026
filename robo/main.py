from pathlib import Path
import sys

from config import carregar_configuracao
from modules.faturas import (
    gerar_relatorio_faturas_excel,
    ler_e_extrair_faturas,
    validar_registros_faturas,
)


COMANDOS = (
    "config",
    "lote",
    "desktop",
    "catalogo",
    "faturas",
    "erp",
    "portal",
    "email",
    "tudo",
)

MENSAGEM_USO = (
    "Uso: python main.py [config|lote|desktop|catalogo|faturas|erp|portal|email|tudo]"
)


def executar_comando_config() -> int:
    cfg = carregar_configuracao()
    for chave, valor, tipo_nome in cfg.para_exibicao():
        print(f"{chave}={valor!r} ({tipo_nome})")
    return 0


def executar_comando_faturas() -> int:
    cfg = carregar_configuracao()
    base_robo = Path(__file__).resolve().parent
    pasta_faturas = cfg.PASTA_DADOS / "faturas"
    caminho_relatorio = (base_robo / "../saida/relatorio_faturas.xlsx").resolve()

    registros_extraidos = ler_e_extrair_faturas(pasta_faturas)
    registros_validados = validar_registros_faturas(registros_extraidos)
    gerar_relatorio_faturas_excel(registros_validados, caminho_relatorio)

    total_ok = sum(1 for item in registros_validados if item.get("status") == "OK")
    total_pendencias = sum(1 for item in registros_validados if item.get("status") == "PENDENCIA")
    total_erros = sum(1 for item in registros_validados if item.get("status") == "ERRO_LEITURA")

    print("\n=== Resumo - Processamento de Faturas ===")
    print(f"Total processado: {len(registros_validados)}")
    print(f"OK: {total_ok}")
    print(f"Pendências: {total_pendencias}")
    print(f"Erros de leitura: {total_erros}")
    print(f"Relatório gerado em: {caminho_relatorio}")
    return 0


def executar_comando(comando: str) -> int:
    comando_normalizado = comando.strip().lower()
    if comando_normalizado == "config":
        return executar_comando_config()
    if comando_normalizado == "faturas":
        return executar_comando_faturas()

    if comando_normalizado in COMANDOS:
        print(f"Comando {comando_normalizado!r} ainda não implementado.")
        return 1

    print(f"Comando desconhecido: {comando!r}", file=sys.stderr)
    print(MENSAGEM_USO, file=sys.stderr)
    return 1


def exibir_menu() -> None:
    print("\n=== ContaFacil BPO - Menu do Robô ===")
    print("1 - Configuração (config)")
    print("2 - Processar lotes de pagamento (lote)")
    print("3 - Lançar no ERP desktop (desktop)")
    print("4 - Raspar catálogo de preços (catalogo)")
    print("5 - Processar faturas em PDF (faturas)")
    print("6 - Lançar faturas na API do ERP (erp)")
    print("7 - Aprovar faturas no portal (portal)")
    print("8 - Enviar resumo por e-mail (email)")
    print("9 - Executar fluxo completo (tudo)")
    print("0 - Sair")


def executar_menu() -> int:
    while True:
        exibir_menu()
        opcao = input("Escolha uma opção: ").strip()

        if opcao == "0":
            print("Encerrando o robô.")
            return 0
        if opcao == "1":
            try:
                executar_comando_config()
            except ValueError as exc:
                print(f"Erro de configuração: {exc}", file=sys.stderr)
        elif opcao in {"2", "3", "4", "5", "6", "7", "8", "9"}:
            mapa_opcoes = {
                "2": "lote",
                "3": "desktop",
                "4": "catalogo",
                "5": "faturas",
                "6": "erp",
                "7": "portal",
                "8": "email",
                "9": "tudo",
            }
            try:
                executar_comando(mapa_opcoes[opcao])
            except Exception as exc:
                print(f"Erro ao executar comando: {exc}", file=sys.stderr)
        else:
            print("Opção inválida. Tente novamente.")


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv

    if not args:
        return executar_menu()

    if len(args) > 1:
        print(MENSAGEM_USO, file=sys.stderr)
        return 1

    try:
        return executar_comando(args[0])
    except ValueError as exc:
        print(f"Erro de configuração: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())