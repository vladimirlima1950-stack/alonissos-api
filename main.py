from fastapi import FastAPI, UploadFile, File, Request
import os
import subprocess
import requests
import base64
from pipeline.translation import t

# Importa o pipeline mestre
from pipeline.apato_000_master_pipeline import processar_cliente

# Importa a função run() do teste de e-mail
from pipeline.teste_envio_email import run as teste_email_run

app = FastAPI()

BASE_CLIENTES = "/app/clientes"


def normalizar_idioma(idioma: str | None) -> str:
    idioma_limpo = (idioma or "PT").strip().upper()
    if idioma_limpo not in {"PT", "EN"}:
        return "PT"
    return idioma_limpo


# ============================================================
# STATUS DA API
# ============================================================

@app.get("/")
def root():
    return {
        "status": "online",
        "message": "API FastAPI funcionando no Railway!",
        "upload": "/upload/{cliente}/{campo}",
        "processar": "/processar/{cliente}?email=EMAIL_DO_CLIENTE",
        "teste_email": "/teste-email"
    }


@app.get("/health")
def health():
    return {"status": "ok"}


# ============================================================
# TESTE DE ENVIO DE E-MAIL
# ============================================================

@app.get("/teste-email")
def teste_email():
    return teste_email_run()


# ============================================================
# UPLOAD DE ARQUIVOS CSV / EXCEL
# ============================================================

@app.post("/upload/{cliente}/{campo}")
async def upload_arquivo(cliente: str, campo: str, arquivo: UploadFile = File(...)):
    pasta_cliente = os.path.join(BASE_CLIENTES, cliente)
    pasta_entrada = os.path.join(pasta_cliente, "entrada")

    os.makedirs(pasta_entrada, exist_ok=True)

    # Remove versões anteriores do mesmo arquivo
    for ext in [".csv", ".xlsx", ".xls"]:
        arquivo_antigo = os.path.join(
            pasta_entrada,
            f"{campo}{ext}"
        )
        if os.path.exists(arquivo_antigo):
            os.remove(arquivo_antigo)

    # Descobre a extensão real do arquivo enviado
    extensao = os.path.splitext(
        arquivo.filename or ""
    )[1].lower()

    # Salva mantendo a extensão original
    caminho_arquivo = os.path.join(
        pasta_entrada,
        f"{campo}{extensao}"
    )

    with open(caminho_arquivo, "wb") as f:
        f.write(await arquivo.read())

    return {
        "status": "OK",
        "mensagem": f"Arquivo {campo}{extensao} recebido para o cliente {cliente}"
    }


# ============================================================
# FUNÇÃO DE ENVIO DE E-MAIL DE ERRO (RESEND API)
# ============================================================

def enviar_email_erro(
    nome_cliente,
    email_destino,
    mensagem_erro,
    idioma_cliente
):
    api_key = os.getenv("RESEND_API_KEY")

    if not api_key:
        print("ERRO: RESEND_API_KEY não encontrada.")
        return

    assunto = t(
        "emails.erro_assunto",
        idioma_cliente
    )

    html_body = t(
        "emails.erro_corpo",
        idioma_cliente
    ).format(
        nome_cliente=nome_cliente,
        mensagem_erro=mensagem_erro
    )

    payload = {
        "from": "MUPE Consultoria <vladimir.lima@mupeconsult.com>",
        "to": [email_destino],
        "subject": assunto,
        "html": html_body
    }

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    try:
        r = requests.post(
            "https://api.resend.com/emails",
            json=payload,
            headers=headers
        )
        print("RESEND ERRO - Status:", r.status_code)
        print("RESEND ERRO - Resposta:", r.text)
    except Exception as e:
        print("ERRO ao enviar email de erro:", e)


# ============================================================
# FUNÇÃO DE ENVIO DE E-MAIL (RESEND API)
# ============================================================

def enviar_email_resend(
    nome_cliente,
    email_destino,
    anexos,
    idioma_cliente
):
    api_key = os.getenv("RESEND_API_KEY")

    if not api_key:
        print("ERRO: RESEND_API_KEY não encontrada no ambiente Railway.")
        return

    assunto = t(
        "emails.principal_assunto",
        idioma_cliente
    ).format(
        nome_cliente=nome_cliente
    )

    html_body = t(
        "emails.principal_corpo",
        idioma_cliente
    ).format(
        nome_cliente=nome_cliente
    )

    lista_anexos = []
    for arquivo in anexos:
        try:
            with open(arquivo, "rb") as f:
                lista_anexos.append({
                    "filename": os.path.basename(arquivo),
                    "content": base64.b64encode(f.read()).decode(),
                    "type": "application/octet-stream"
                })
        except Exception as e:
            print(f"ERRO ao anexar {arquivo}: {e}")

    payload = {
        "from": "MUPE Consultoria <vladimir.lima@mupeconsult.com>",
        "to": [email_destino],
        "subject": assunto,
        "html": html_body,
        "attachments": lista_anexos
    }

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    try:
        r = requests.post(
            "https://api.resend.com/emails",
            json=payload,
            headers=headers
        )
        print("RESEND — Status:", r.status_code)
        print("RESEND — Resposta:", r.text)
    except Exception as e:
        print("ERRO ao enviar via Resend:", e)


# ============================================================
# PROCESSAMENTO EM BACKGROUND (SEM TIMEOUT)
# ============================================================

@app.post("/processar/{cliente}")
def processar(request: Request, cliente: str):
    email_cliente = request.query_params.get("email")
    nome_cliente = request.query_params.get("nome") or ""
    idioma_cliente = normalizar_idioma(
        request.query_params.get("idioma", "PT")
    )

    print("CLIENTE:", cliente)
    print("NOME:", nome_cliente)
    print("EMAIL:", email_cliente)
    print("IDIOMA:", idioma_cliente)

    if not email_cliente:
        return {
            "status": "ERRO",
            "mensagem": "E-mail do cliente não foi enviado pelo site."
        }

    pasta_cliente = os.path.join(BASE_CLIENTES, cliente)
    pasta_entrada = os.path.join(pasta_cliente, "entrada")
    pasta_processamento = os.path.join(pasta_cliente, "processamento")
    pasta_saida = os.path.join(pasta_cliente, "saida")
    pasta_logs = os.path.join(pasta_cliente, "logs")

    for pasta in (pasta_entrada, pasta_processamento, pasta_saida, pasta_logs):
        os.makedirs(pasta, exist_ok=True)

    print("PROCESSAMENTO AGENDADO — rodará em background")

    codigo_sub = f"""
import os
import glob
from pipeline.apato_000_master_pipeline import processar_cliente
from main import enviar_email_resend, enviar_email_erro

cliente = {cliente!r}
email_cliente = {email_cliente!r}
nome_cliente = {nome_cliente!r}
idioma_cliente = {idioma_cliente!r}

print("IDIOMA NO SUBPROCESSO:", idioma_cliente)

pasta_cliente = os.path.join({BASE_CLIENTES!r}, cliente)
pasta_saida = os.path.join(pasta_cliente, "saida")

with open(os.path.join(pasta_cliente, "idioma.txt"), "w", encoding="utf-8") as f:
    f.write(idioma_cliente)

# Limpa arquivos anteriores da pasta de saída para evitar anexos misturados
for arq_antigo in glob.glob(os.path.join(pasta_saida, "*")):
    if os.path.isfile(arq_antigo):
        os.remove(arq_antigo)

try:
    processar_cliente(pasta_cliente, idioma_cliente)
    anexos = [p for p in glob.glob(os.path.join(pasta_saida, "*")) if os.path.isfile(p)]
    enviar_email_resend(
        nome_cliente,
        email_cliente,
        anexos,
        idioma_cliente
    )
except Exception as e:
    enviar_email_erro(
        nome_cliente,
        email_cliente,
        str(e),
        idioma_cliente
    )

print("PROCESSAMENTO + EMAIL FINALIZADOS")
"""

    subprocess.Popen(["python3", "-c", codigo_sub])

    return {
        "status": "OK",
        "mensagem": "Processamento iniciado em background. O e-mail será enviado automaticamente."
    }