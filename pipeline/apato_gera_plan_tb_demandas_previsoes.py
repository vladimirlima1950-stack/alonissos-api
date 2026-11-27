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
        # CONSULTA AO BANCO DE DADOS
        # ============================================================
        df = con.execute("SELECT * FROM tb_dmd_fcst_res_fim").df()
    finally:
        con.close()

    # ============================================================
    # Cabeçalhos e campos (mantidos exatamente como no PHP)
    # ============================================================

    titulos = [
        t("columns.frequencia_pedidos", idioma),
        t("columns.importancia_faturamento", idioma),
        t("columns.sku_numero", idioma),

        t("columns.corr_menos24", idioma),
        t("columns.corr_menos23", idioma),
        t("columns.corr_menos22", idioma),
        t("columns.corr_menos21", idioma),
        t("columns.corr_menos20", idioma),
        t("columns.corr_menos19", idioma),
        t("columns.corr_menos18", idioma),
        t("columns.corr_menos17", idioma),
        t("columns.corr_menos16", idioma),
        t("columns.corr_menos15", idioma),
        t("columns.corr_menos14", idioma),
        t("columns.corr_menos13", idioma),
        t("columns.corr_menos12", idioma),
        t("columns.corr_menos11", idioma),
        t("columns.corr_menos10", idioma),
        t("columns.corr_menos9", idioma),
        t("columns.corr_menos8", idioma),
        t("columns.corr_menos7", idioma),
        t("columns.corr_menos6", idioma),
        t("columns.corr_menos5", idioma),
        t("columns.corr_menos4", idioma),
        t("columns.corr_menos3", idioma),
        t("columns.corr_menos2", idioma),
        t("columns.corr_menos1", idioma),

        t("columns.mes_corrente", idioma),

        t("columns.corr_mais1", idioma),
        t("columns.corr_mais2", idioma),
        t("columns.corr_mais3", idioma),
        t("columns.corr_mais4", idioma),
        t("columns.corr_mais5", idioma),
        t("columns.corr_mais6", idioma),
        t("columns.corr_mais7", idioma),
        t("columns.corr_mais8", idioma),
        t("columns.corr_mais9", idioma),
        t("columns.corr_mais10", idioma),
        t("columns.corr_mais11", idioma)
    ]

    campos = [
        'class_pedidos', 'class_valores', 'sku',
        'corr_menos24', 'corr_menos23', 'corr_menos22', 'corr_menos21', 'corr_menos20', 'corr_menos19', 'corr_menos18',
        'corr_menos17', 'corr_menos16', 'corr_menos15', 'corr_menos14', 'corr_menos13', 'corr_menos12', 'corr_menos11',
        'corr_menos10', 'corr_menos9', 'corr_menos8', 'corr_menos7', 'corr_menos6', 'corr_menos5', 'corr_menos4', 'corr_menos3',
        'corr_menos2', 'corr_menos1', 'corr', 'corr_mais1', 'corr_mais2', 'corr_mais3', 'corr_mais4', 'corr_mais5',
        'corr_mais6', 'corr_mais7', 'corr_mais8', 'corr_mais9', 'corr_mais10', 'corr_mais11'
    ]

    # ============================================================
    # CRIAÇÃO DA PLANILHA
    # ============================================================
    wb = Workbook()
    ws = wb.active
    ws.title = "Demand Forecasts" if en else "Demandas e Previsoes"

    # Cabeçalhos
    for idx, titulo in enumerate(titulos, start=1):
        cell = ws.cell(row=1, column=idx)
        cell.value = titulo
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        ws.column_dimensions[cell.column_letter].width = 15

    # ============================================================
    # LINHAS DE DADOS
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

            # Formatação numérica igual ao PHP
            if "corr" in campo or isinstance(valor, (int, float)):
                cell.number_format = numbers.FORMAT_NUMBER

        linha += 1

    # ============================================================
    # SALVA ARQUIVO
    # ============================================================
    nome_arquivo = obter_nome_arquivo_saida("demandas_previsoes", idioma)
    caminho_arquivo = os.path.join(pasta_saida, nome_arquivo)
    wb.save(caminho_arquivo)

    print(f"Planilha gerada com sucesso em: {caminho_arquivo}")

    return caminho_arquivo