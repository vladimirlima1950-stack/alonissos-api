import os
import duckdb
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, numbers
from pipeline.translation import t, ler_idioma


pd.set_option('display.max_columns', None)
pd.set_option('display.width', 1000)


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


# ============================================================
# Função para localizar colunas ignorando maiúsculas/minúsculas
# ============================================================
def encontrar_coluna(con, tabela, palavra):
    palavra = palavra.lower()
    cols = con.execute(f"DESCRIBE {tabela}").fetchdf()["column_name"].tolist()

    for c in cols:
        if palavra in c.lower():
            return c

    raise Exception(f"Nenhuma coluna contendo '{palavra}' encontrada na tabela {tabela}.")


# ============================================================
# Função principal
# ============================================================
def run(pasta_cliente):

    idioma = ler_idioma(pasta_cliente)
    en = (idioma or "PT").strip().upper() == "EN"

    pasta_saida = os.path.join(pasta_cliente, "saida")
    os.makedirs(pasta_saida, exist_ok=True)

    pasta_processamento = os.path.join(pasta_cliente, "processamento")
    caminho_banco = os.path.join(pasta_processamento, "previsao.duckdb")

    print("Conectando ao DuckDB:", caminho_banco)
    con = duckdb.connect(caminho_banco, read_only=False)

    tabela = "tb_estoques_valores_fim"

    # ============================================================
    # Localiza automaticamente as colunas (case-insensitive)
    # ============================================================
    col_class_ped = encontrar_coluna(con, tabela, "class_abc_ped")
    col_class_val = encontrar_coluna(con, tabela, "class_abc_val")
    col_sku       = encontrar_coluna(con, tabela, "sku")
    col_qtde      = encontrar_coluna(con, tabela, "qtde")
    col_custo     = encontrar_coluna(con, tabela, "custo_unit")
    col_total     = encontrar_coluna(con, tabela, "total_valor_sku")
    col_porc      = encontrar_coluna(con, tabela, "porc_valor_estoque")

    # ============================================================
    # Consulta ao banco usando os nomes reais das colunas
    # ============================================================
    df = con.execute(f"""
        SELECT 
            {col_class_ped},
            {col_class_val},
            {col_sku},
            {col_qtde},
            {col_custo},
            {col_total},
            {col_porc}
        FROM {tabela}
    """).df()

    # ============================================================
    # Títulos e campos (mantidos como no PHP)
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
        col_class_ped, col_class_val, col_sku,
        col_qtde, col_custo, col_total, col_porc
    ]

    # ============================================================
    # Criação da planilha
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
    # Preenchendo dados
    # ============================================================
    for row_idx, row in df.iterrows():
        excel_row = row_idx + 2
        for col_idx, campo in enumerate(campos, start=1):
            cell = ws.cell(row=excel_row, column=col_idx)
            valor = row[campo]

            # Alinhamento
            if campo == col_sku:
                cell.alignment = Alignment(horizontal="center")

            elif campo in [col_qtde, col_custo, col_total, col_porc]:
                cell.alignment = Alignment(horizontal="right")

            else:
                cell.alignment = Alignment(horizontal="center")

            # Valor
            cell.value = float(valor) if isinstance(valor, (int, float)) else valor

            # Formatação monetária
            if campo in [col_custo, col_total]:
                cell.number_format = '#,##0.00'

            # Percentual
            if campo == col_porc:
                cell.number_format = '0.00%'

    # ============================================================
    # Salva a planilha
    # ============================================================
    nome_arquivo = obter_nome_arquivo_saida("estoques_valores", idioma)
    caminho_planilha = os.path.join(pasta_saida, nome_arquivo)
    wb.save(caminho_planilha)

    print(f"Planilha gerada com sucesso em: {caminho_planilha}")
    return con