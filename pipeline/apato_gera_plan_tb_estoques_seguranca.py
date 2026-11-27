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
        # CONSULTA AO BANCO
        # ============================================================
        df = con.execute("""
            SELECT class_abc_pedidos, class_abc_valores, sku,
                   es_mes_corrente, es_corr_mais1, es_corr_mais2, es_corr_mais3,
                   es_corr_mais4, es_corr_mais5, es_corr_mais6, es_corr_mais7,
                   es_corr_mais8, es_corr_mais9, es_corr_mais10, es_corr_mais11
            FROM tb_estoq_segur_12meses_res_fim
        """).df()
    finally:
        con.close()

    # ============================================================
    # TÍTULOS E CAMPOS (mantidos exatamente como no PHP)
    # ============================================================

    titulos = [
        t("columns.frequencia_pedidos", idioma),
        t("columns.importancia_faturamento", idioma),
        t("columns.sku_numero", idioma),

        t("columns.es_mes_corrente", idioma),
        t("columns.es_corr_mais1", idioma),
        t("columns.es_corr_mais2", idioma),
        t("columns.es_corr_mais3", idioma),
        t("columns.es_corr_mais4", idioma),
        t("columns.es_corr_mais5", idioma),
        t("columns.es_corr_mais6", idioma),
        t("columns.es_corr_mais7", idioma),
        t("columns.es_corr_mais8", idioma),
        t("columns.es_corr_mais9", idioma),
        t("columns.es_corr_mais10", idioma),
        t("columns.es_corr_mais11", idioma)
    ]

    campos = [
        'class_abc_pedidos', 'class_abc_valores', 'sku',
        'es_mes_corrente', 'es_corr_mais1', 'es_corr_mais2', 'es_corr_mais3',
        'es_corr_mais4', 'es_corr_mais5', 'es_corr_mais6', 'es_corr_mais7',
        'es_corr_mais8', 'es_corr_mais9', 'es_corr_mais10', 'es_corr_mais11'
    ]

    # ============================================================
    # CRIAÇÃO DA PLANILHA
    # ============================================================
    wb = Workbook()
    ws = wb.active
    ws.title = "Safety Stocks" if en else "Estoques de Seguranca"

    # Cabeçalhos
    for idx, titulo in enumerate(titulos, start=1):
        cell = ws.cell(row=1, column=idx)
        cell.value = titulo
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        ws.column_dimensions[cell.column_letter].width = 15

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

            # Formatação numérica igual ao PHP
            if campo.startswith("es_") and isinstance(valor, (int, float)):
                cell.number_format = numbers.FORMAT_NUMBER

        linha += 1

    # ============================================================
    # SALVA ARQUIVO
    # ============================================================
    nome_arquivo = obter_nome_arquivo_saida("estoques_seguranca", idioma)
    caminho_arquivo = os.path.join(pasta_saida, nome_arquivo)
    wb.save(caminho_arquivo)

    print(f"Planilha gerada com sucesso em: {caminho_arquivo}")

    return caminho_arquivo