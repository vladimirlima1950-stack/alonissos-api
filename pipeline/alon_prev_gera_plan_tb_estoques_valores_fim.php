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

    pasta_saida = os.path.join(pasta_cliente, "saida")
    os.makedirs(pasta_saida, exist_ok=True)

    caminho_duckdb = os.path.join(pasta_cliente, "processamento", "previsao.duckdb")

    con = duckdb.connect(caminho_duckdb, read_only=False)

    try:
        # ============================================================
        # CONSULTA AO BANCO (ESTOQUES VALORES)
        # ============================================================
        df = con.execute("""
            SELECT class_abc_pedidos, class_abc_valores, sku,
                   qtde, custo_unit, total_valor_sku, porc_valor_estoque
            FROM tb_estoques_valores_fim
        """).df()
    finally:
        con.close()

    # ============================================================
    # TÍTULOS E CAMPOS
    # ============================================================
    titulos = [
        t("columns.frequencia_pedidos", idioma),
        t("columns.importancia_faturamento", idioma),
        t("columns.sku_numero", idioma),
        t("columns.qtde_estoque", idioma),
        t("columns.custo_unitario", idioma),
        t("columns.valor_total_estoque", idioma),
        t("columns.perc_valor_estoque", idioma)
    ]

    campos = [
        'class_abc_pedidos', 'class_abc_valores', 'sku',
        'qtde', 'custo_unit', 'total_valor_sku', 'porc_valor_estoque'
    ]

    # ============================================================
    # CRIAÇÃO DA PLANILHA
    # ============================================================
    wb = Workbook()
    ws = wb.active
    ws.title = "Inventory Values" if en else "Estoques Valores"

    # Cabeçalhos
    for idx, titulo in enumerate(titulos, start=1):
        cell = ws.cell(row=1, column=idx)
        cell.value = titulo
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        ws.column_dimensions[cell.column_letter].width = 18

    # ============================================================
    # PREENCHENDO DADOS
    # ============================================================
    linha = 2

    for _, row in df.iterrows():
        for col_idx, campo in enumerate(campos, start=1):

            valor = row[campo]
            cell = ws.cell(row=linha, column=col_idx)

            # Alinhamento igual ao PHP
            if campo == "sku":
                cell.alignment = Alignment(horizontal="left")
            else:
                cell.alignment = Alignment(horizontal="center")

            # Valor
            if isinstance(valor, (int, float)):
                cell.value = float(valor)
            else:
                cell.value = valor

            # Formatação numérica específica por campo
            if isinstance(valor, (int, float)):
                if campo == "qtde":
                    cell.number_format = numbers.FORMAT_NUMBER
                elif campo in ("custo_unit", "total_valor_sku"):
                    cell.number_format = numbers.FORMAT_NUMBER_COMMA_SEPARATED2
                elif campo == "porc_valor_estoque":
                    cell.number_format = numbers.FORMAT_PERCENTAGE_00

        linha += 1

    # ============================================================
    # SALVA ARQUIVO
    # ============================================================
    nome_arquivo = obter_nome_arquivo_saida("estoques_valores", idioma)
    caminho_arquivo = os.path.join(pasta_saida, nome_arquivo)
    wb.save(caminho_arquivo)

    print(f"Planilha gerada com sucesso em: {caminho_arquivo}")

    return caminho_arquivo