import os
import duckdb

def run(pasta_cliente):

    pasta_processamento = os.path.join(pasta_cliente, "processamento")
    caminho_banco = os.path.join(pasta_processamento, "previsao.duckdb")

    con = duckdb.connect(database=caminho_banco, read_only=False)

    print("Iniciando apato_092_notrend1...")

    # ============================================================
    # Fase 1 — Criar tabela base com todos os SKUs
    # ============================================================
    con.execute("DROP TABLE IF EXISTS tb_A_nonsazon12_notrend_fase1")
    con.execute("""
        CREATE TABLE tb_A_nonsazon12_notrend_fase1 AS
        SELECT sku, qtde_pedida, ordem
        FROM tb_A_nonsazon1
        ORDER BY sku, ordem
    """)

    # ============================================================
    # Fase 1.5 — Remover SKUs com tendência 'notrend'
    # ============================================================
    con.execute("DROP TABLE IF EXISTS tb_aux22")
    con.execute("""
        CREATE TABLE tb_aux22 AS
        SELECT DISTINCT sku, trend_notrend
        FROM tb_A_trend3_somas_e_medias_fase1
    """)

    con.execute("DELETE FROM tb_aux22 WHERE trend_notrend = 'notrend'")

    con.execute("""
        DELETE FROM tb_A_nonsazon12_notrend_fase1
        USING tb_aux22
        WHERE tb_A_nonsazon12_notrend_fase1.sku = tb_aux22.sku
    """)


    # ============================================================
    # Fase 1.6 — Segunda limpeza de outliers
    # Aplicada apenas aos SKUs Não Sazonais + Sem Tendência
    # com alta variabilidade (CV > 1,50)
    # ============================================================

    # estatísticas por SKU

    con.execute("DROP TABLE IF EXISTS tb_zscore2_stats")

    con.execute("""
        CREATE TABLE tb_zscore2_stats AS
        SELECT
            sku,
            AVG(qtde_pedida) AS media_z2,
            COALESCE(
                STDDEV_POP(qtde_pedida),
                0
            ) AS desvpad_z2,

            CASE
                WHEN AVG(qtde_pedida) > 0
                THEN
                    COALESCE(
                        STDDEV_POP(qtde_pedida),
                        0
                    ) /
                    AVG(qtde_pedida)
                ELSE 0
            END AS cv_z2

        FROM tb_A_nonsazon12_notrend_fase1
        GROUP BY sku
    """)

    # adiciona colunas auxiliares

    con.execute("""
        ALTER TABLE tb_A_nonsazon12_notrend_fase1
        ADD COLUMN media_z2 DOUBLE
    """)

    con.execute("""
        ALTER TABLE tb_A_nonsazon12_notrend_fase1
        ADD COLUMN desvpad_z2 DOUBLE
    """)

    con.execute("""
        ALTER TABLE tb_A_nonsazon12_notrend_fase1
        ADD COLUMN cv_z2 DOUBLE
    """)

    con.execute("""
        ALTER TABLE tb_A_nonsazon12_notrend_fase1
        ADD COLUMN zscore_z2 DOUBLE
    """)

    # carrega média, desvio e CV

    con.execute("""
        UPDATE tb_A_nonsazon12_notrend_fase1
        SET
            media_z2 = s.media_z2,
            desvpad_z2 = s.desvpad_z2,
            cv_z2 = s.cv_z2
        FROM tb_zscore2_stats s
        WHERE tb_A_nonsazon12_notrend_fase1.sku = s.sku
    """)

    # calcula zscore

    con.execute("""
        UPDATE tb_A_nonsazon12_notrend_fase1
        SET zscore_z2 =
            CASE
                WHEN desvpad_z2 <= 0 THEN 0
                ELSE
                    (qtde_pedida - media_z2)
                    /
                    desvpad_z2
            END
    """)

    # segunda correção
    # somente para séries muito erráticas

    con.execute("""
        UPDATE tb_A_nonsazon12_notrend_fase1
        SET qtde_pedida =
            media_z2
            + (2 * desvpad_z2)

        WHERE
            cv_z2 > 1.50
            AND
            zscore_z2 > 3
    """)

    # limpeza de tabelas auxiliares

    con.execute("DROP TABLE IF EXISTS tb_zscore2_stats")



    # ============================================================
    # Fase 2 — Aplicar fatores de suavização
    # ============================================================
    con.execute("DROP TABLE IF EXISTS tb_A_nonsazon12_notrend_fase2")
    con.execute("""
        CREATE TABLE tb_A_nonsazon12_notrend_fase2 AS
        SELECT * FROM tb_A_nonsazon12_notrend_fase1
    """)

    con.execute("ALTER TABLE tb_A_nonsazon12_notrend_fase2 ADD COLUMN fatores DECIMAL(10,2)")

    con.execute("""
        UPDATE tb_A_nonsazon12_notrend_fase2
        SET fatores = qtde_pedida * coef
        FROM tb_fatores_suaviz
        WHERE ordem = id_ordem2
    """)

    # ============================================================
    # Fase 3 — Calcular previsões
    # ============================================================
    con.execute("DROP TABLE IF EXISTS tb_A_nonsazon12_notrend_fase3")
    con.execute("""
        CREATE TABLE tb_A_nonsazon12_notrend_fase3 AS
        SELECT * FROM tb_A_nonsazon12_notrend_fase2
    """)

    con.execute("ALTER TABLE tb_A_nonsazon12_notrend_fase3 ADD COLUMN previsao DECIMAL(10,2)")

    con.execute("DROP TABLE IF EXISTS tb_nonsazon_notrend_aux7")
    con.execute("""
        CREATE TABLE tb_nonsazon_notrend_aux7 AS
        SELECT sku, SUM(fatores) AS soma
        FROM tb_A_nonsazon12_notrend_fase2
        GROUP BY sku
    """)

    con.execute("""
        UPDATE tb_A_nonsazon12_notrend_fase3
        SET previsao = soma
        FROM tb_nonsazon_notrend_aux7
        WHERE tb_A_nonsazon12_notrend_fase3.sku = tb_nonsazon_notrend_aux7.sku
    """)

    print("Procedimento apato_092_notrend1 executado com sucesso.")

    con.close()
