# PDD – Process Definition Document

## 1. Identificação
- **Projeto:** Automação ContaFacil BPO
- **Tipo:** Automação de processos administrativos e financeiros.
- **Linguagem:** Python.

## 2. Objetivo
Descrever o processo de automação das atividades de processamento de pagamentos, análise de fornecedores, leitura de faturas e integração com sistemas externos.

## 3. Processo de entrada
Os dados utilizados pela automação incluem:
- Arquivos CSV contendo lotes de pagamentos.
- Planilha Excel com cadastro de fornecedores.
- Arquivos PDF contendo faturas.

## 4. Regras de negócio
Descrever as regras implementadas para:
- Validação de valores e datas.
- Validação de CNPJ e situação cadastral dos fornecedores.
- Aplicação dos limites de alçada.
- Identificação de pagamentos que exigem auditoria.
- Identificação de faturas com informações ausentes ou inconsistentes.

## 5. Etapas da automação
Registrar as etapas efetivamente implementadas:
- Carregamento das configurações.
- Processamento dos lotes.
- Extração e validação de faturas.
- Geração dos relatórios.

## 6. Exceções e tratamento de erros
Descrever como o sistema trata:
- Arquivos inválidos ou ilegíveis.
- Dados obrigatórios ausentes.
- Valores inválidos.
- Fornecedores não cadastrados ou inativos.
- Falhas durante o processamento.

## 7. Saídas
- Relatório de processamento dos lotes em CSV.
- Relatório de faturas em Excel.
- Registros de pendências e erros, conforme as funcionalidades implementadas.

## 8. Sistemas e tecnologias
- Python.
- Pandas.
- OpenPyXL.
- pypdf.
- PowerShell.
- Visual Studio Code.

## 9. Limitações e observações
Registrar funcionalidades ainda não implementadas, integrações pendentes e limitações identificadas durante os testes.