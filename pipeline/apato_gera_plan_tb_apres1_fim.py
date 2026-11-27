import os
import duckdb
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, numbers
from pipeline.translation import t, ler_idioma


def obter_nome_arquivo_saida(chave_relatorio, idioma="PT"):
    lang = (idioma or "PT").strip().upper()
    en = lang == "EN"
    nomes = {
        "mrp": ("mrp.xlsx", "mrp.xlsx"),
        "apres1": ("tabela_apres1.xlsx", "summary_table_1.xlsx"),
        "apres2": ("tabela_apres2.xlsx", "summary_table_2.xlsx"),
        "demandas_previsoes": ("tabela_demandas_previsoes.xlsx", "demand_forecasts.xlsx"),
        "estoques_seguranca": ("tabela_estoques_seguranca.xlsx", "safety_stocks.xlsx"),
        "estoques_valores": ("tabela_estoques_valores.xlsx", "inventory_values.xlsx"),
    }
    nome_pt, nome_en = nomes[chave_relatorio]
    return nome_en if en else nome_pt


def run(pasta_cliente):

    idioma = ler_idioma(pasta_cliente)
    en = (idioma or "PT").strip().upper() == "EN"

    print("IDIOMA LIDO:", idioma)

    pasta_saida = os.path.join(pasta_cliente, "saida")
    os.makedirs(pasta_saida, exist_ok=True)

    caminho_duckdb = os.path.join(pasta_cliente, "processamento", "previsao.duckdb")

    con = duckdb.connect(caminho_duckdb, read_only=False)

    try:
        # ============================================================
        # CONSULTA AO BANCO
        # ============================================================
        df = con.execute("""
            SELECT sku, ativo_inativo, class_pedidos, class_custo,
                   qtde_pedidos, porc_pedidos, custo_12meses,
                   porc_custo_12meses, custo_estoque, porc_custo_estoque,
                   giro_estoque_sku, cobertura_semanas_sku
            FROM tb_apres1_fim
        """).df()
    finally:
        con.close()

    # ============================================================
    # CRIA PLANILHA
    # ============================================================
    wb = Workbook()
    ws = wb.active
    ws.title = "Summary Table 1" if en else "Tabela Apres 1"

    headers = [
        t("columns.sku_numero", idioma),
        t("columns.ativo_inativo", idioma),
        t("columns.frequencia_pedidos", idioma),
        t("columns.importancia_faturamento", idioma),
        t("columns.qtde_pedidos_12m", idioma),
        t("columns.perc_pedidos_12m", idioma),
        t("columns.custo_produto_12m", idioma),
        t("columns.perc_custo_12m", idioma),
        t("columns.custo_estoque", idioma),
        t("columns.perc_custo_estoque", idioma),
        t("columns.giro_estoque", idioma),
        t("columns.cobertura_semanas", idioma)
    ]

    ws.append(headers)

    # Estilo do cabeçalho
    for col in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col)
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal="center")
        ws.column_dimensions[cell.column_letter].width = 20

    # ============================================================
    # INSERE DADOS
    # ============================================================
    for _, row in df.iterrows():
        ws.append([
            row["sku"],
            row["ativo_inativo"],
            row["class_pedidos"],
            row["class_custo"],
            int(row["qtde_pedidos"]),
            float(row["porc_pedidos"]),
            float(row["custo_12meses"]),
            float(row["porc_custo_12meses"]),
            float(row["custo_estoque"]),
            float(row["porc_custo_estoque"]),
            float(row["giro_estoque_sku"]),
            float(row["cobertura_semanas_sku"])
        ])

    # ============================================================
    # FORMATOS NUMÉRICOS
    # ============================================================
    totalLinhas = len(df) + 1

    for row in range(2, totalLinhas + 1):
        ws[f"E{row}"].number_format = numbers.FORMAT_NUMBER
        ws[f"F{row}"].number_format = numbers.FORMAT_PERCENTAGE_00
        ws[f"G{row}"].number_format = numbers.FORMAT_NUMBER_COMMA_SEPARATED1
        ws[f"H{row}"].number_format = numbers.FORMAT_PERCENTAGE_00
        ws[f"I{row}"].number_format = numbers.FORMAT_NUMBER_COMMA_SEPARATED1
        ws[f"J{row}"].number_format = numbers.FORMAT_PERCENTAGE_00
        ws[f"K{row}"].number_format = numbers.FORMAT_NUMBER_COMMA_SEPARATED1
        ws[f"L{row}"].number_format = numbers.FORMAT_NUMBER_COMMA_SEPARATED1

    # ============================================================
    # SALVA ARQUIVO
    # ============================================================
    nome_arquivo = obter_nome_arquivo_saida("apres1", idioma)
    caminho_arquivo = os.path.join(pasta_saida, nome_arquivo)
    wb.save(caminho_arquivo)

    print(f"Planilha gerada com sucesso em: {caminho_arquivo}")

    return caminho_arquivo