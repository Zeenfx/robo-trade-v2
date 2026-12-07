"""Parametros e credenciais. Tudo ajustavel por variavel de ambiente ou aqui."""
import os

def _load_env(path=".env"):
    """Carrega .env simples (CHAVE=valor) sem sobrescrever variaveis ja definidas."""
    here = os.path.dirname(os.path.abspath(__file__))
    p = os.path.join(here, path)
    if os.path.exists(p):
        for line in open(p, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

_load_env()

def _clean(v):
    """Remove espacos, quebras de linha e aspas coladas junto com o valor da variavel."""
    return (v or "").strip().strip("'\"").strip()

def _clean_token(v):
    v = _clean(v)
    return v[3:] if v.lower().startswith("bot") and ":" in v[3:] else v   # '/botTOKEN' colado por engano

BRAPI_TOKEN = _clean(os.getenv("BRAPI_TOKEN") or os.getenv("BRAPI_API_KEY", ""))
BRAPI_BASE = "https://brapi.dev/api/v2"
TELEGRAM_BOT_TOKEN = _clean_token(os.getenv("TELEGRAM_BOT_TOKEN") or os.getenv("TELEGRAM_TOKEN", ""))
TELEGRAM_CHAT_ID = _clean(os.getenv("TELEGRAM_CHAT_ID", ""))
_HERE = os.path.dirname(os.path.abspath(__file__))
_VOL = os.getenv("RAILWAY_VOLUME_MOUNT_PATH", "")
ON_RAILWAY = bool(os.getenv("RAILWAY_ENVIRONMENT") or os.getenv("RAILWAY_PROJECT_ID"))
_EXPLICIT_DB = os.getenv("DB_PATH") or os.getenv("DATABASE_PATH")
DB_PATH = _EXPLICIT_DB or (os.path.join(_VOL, "robo_trade.db") if _VOL else os.path.join(_HERE, "robo_trade.db"))
DB_PERSISTENT = bool(_EXPLICIT_DB or _VOL) or not ON_RAILWAY   # no Railway sem Volume o banco some a cada execucao
DRY_RUN = os.getenv("DRY_RUN", "false").lower() == "true"
# Link do Profit ({ticker} = codigo da opcao ou do ativo). "off" desativa.
PROFIT_LINK_TEMPLATE = os.getenv("PROFIT_LINK_TEMPLATE", "https://profitchart.com.br/chart?ticker={ticker}&timeframe=5m")
TZ = "America/Sao_Paulo"
# Mensagem das 09:30 com a watchlist (desligada: especificacao pede nenhum aviso antes do sinal completo)
# Regra B: IV nao bloqueia (so etiqueta). IV_GATE=true volta ao bloqueio Rank<=25 e Pct<=30 (regra A).
IV_GATE = os.getenv("IV_GATE", "false").lower() == "true"
ATR_TO_SIGMA = 0.8           # converte ATR D1 em desvio-padrao diario aproximado

# === NOVAS REGRAS (dez/2026) ===
PAUSAR_PUTS = os.getenv("PAUSAR_PUTS", "1") == "1"   # Puts pausados por padrao. PAUSAR_PUTS=0 reativa sem filtro extra

# Condicoes para liberar PUT mesmo com PAUSAR_PUTS=True
PUT_BOVA_QUEDA_MIN = float(os.getenv("PUT_BOVA_QUEDA_MIN", "-0.8"))     # BOVA11 precisa cair pelo menos 0.8%
PUT_VOLUME_MIN = float(os.getenv("PUT_VOLUME_MIN", "1.8"))              # Volume minimo mais alto para PUT
PUT_ROMPIMENTO_MIN_PCT = float(os.getenv("PUT_ROMPIMENTO_MIN_PCT", "1.2"))  # Fechamento pelo menos 1.2% abaixo do nivel

# Filtro de mercado invertido
FILTRO_MERCADO = os.getenv("FILTRO_MERCADO", "1") == "1"
CALL_BOVA_MIN = float(os.getenv("CALL_BOVA_MIN", "-0.3"))   # CALL so se BOVA11 >= -0.3%
PUT_BOVA_MAX = float(os.getenv("PUT_BOVA_MAX", "-0.6"))     # PUT so se BOVA11 <= -0.6%

IBOV_ALERT_PCT = 5.0   # variacao do Ibovespa no dia (em %) a partir da qual o alerta traz aviso de dia atipico
LATE_PCT = float(os.getenv("LATE_PCT", "1.5"))               # descarta se o preco ja andou mais que isso do nivel rompido
TIME_EXIT_DAYS = 10          # sugestao de saida: vencimento menos N dias
IV_TAG_EXPENSIVE_RANK = 50   # Rank acima disso = cara (material de estudo: nao comprar com IV acima de 50)
SHADOW = os.getenv("SHADOW", "true").lower() == "true"   # registra em segredo sinais das regras B/C de IV
SHADOW_C_RANK_MAX = 60
# Conferencia unica: IV/Rank/Pct de um ativo em datas passadas (formato TICKER:AAAA-MM-DD,AAAA-MM-DD). Roda 1x por valor.
CHECK_IV = os.getenv("CHECK_IV", "MGLU3:2026-09-29,2026-09-30,2026-10-01,2026-10-02,2026-10-05,2026-10-06")
WATCHLIST_MSG = os.getenv("WATCHLIST_MSG", "false").lower() == "true"

DEFAULT_UNIVERSE = [
    "PETR4", "VALE3", "PRIO3", "BBAS3", "B3SA3", "BBDC4", "AXIA3", "ITUB4", "BPAC11",
    "ABEV3", "ITSA4", "MGLU3", "CSNA3", "RENT3", "LREN3", "WEGE3", "SUZB3",
]
UNIVERSE = [t.strip().upper() for t in os.getenv("UNIVERSE", "").split(",") if t.strip()] or DEFAULT_UNIVERSE

# --- Filtro de IV (opcao barata) ---
IV_WINDOW = 252
IV_MIN_HISTORY = 60          # minimo de pregoes para calcular rank/percentile
IV_RANK_MAX = 25
IV_PERCENTILE_MAX = 30
IV_TARGET_DTE = 40           # vencimento escolhido para medir IV ATM
IV_MIN_DTE = 25
IV_MAX_DTE = 70

# --- Gatilho grafico ---
BREAKOUT_LOOKBACK = 20       # rompimento de max/min dos ultimos N pregoes
VR_MIN = float(os.getenv("VR_MIN", "1.6"))   # volume relativo minimo (subiu de 1.2 para 1.6)
M15_CONFIRM_CLOSES = int(os.getenv("M15_CONFIRM_CLOSES", "3"))       # agora exige 3 fechamentos M15 consecutivos alem do nivel
ATR_PERIOD = 14
STOP_ATR_BUFFER = 0.5        # stop = nivel rompido -/+ 0.5 ATR
MAX_STOP_ATR = 2.0           # descarta se stop > 2 ATR do preco
RR_TARGET = 2.0              # alvo = 2x o risco
MAX_CANDIDATES_PER_CYCLE = 5
SESSION_START_H, SESSION_END_H = 10.0, 18.0   # para ritmo de volume

# --- Selecao da opcao ---
DELTA_MIN, DELTA_MAX = 0.40, 0.60
MIN_OPEN_INTEREST = 500
MIN_VOLUME = 50
MAX_SPREAD_PCT = 8.0
OPT_MIN_DTE, OPT_MAX_DTE = 25, 65   # janela larga o bastante para sempre haver um vencimento mensal
OPTION_LOT = 100            # lote padrao de opcoes na B3
OPTION_STOP_LOSS_PCT = 50    # manejo: sair se premio perder 50%

RISK_FREE = 0.145
MAX_LOSS_TRADE = float(os.getenv("MAX_LOSS_TRADE", "50"))   # perda maxima aceita por operacao (R$), usada na quantidade sugerida   # taxa livre de risco aproximada (Selic) para estimar preco de opcao

E1_MERCADO = os.getenv("E1_MERCADO", "1") == "1"   # 17/11: monitor de 5 min avisa so o primeiro E do dia (ate 12:00) com o BOVA11 a favor (placar de 5 min: unico recorte positivo); E1_MERCADO=0 volta a A, D e E
SAIDA_STOP = os.getenv("SAIDA_STOP", "1") == "1"   # 17/11: aviso de saida do monitor de 5 min = devolve 2,5 ATR do melhor ponto desde a entrada; SAIDA_STOP=0 volta a linha/histograma

REPIQUE_ENTRADA = os.getenv("REPIQUE_ENTRADA", "1") == "1"   # 18/11: alerta de entrada de 5 min = repique de CALL (3% sobre o fechamento de ontem, vindo da minima de 20 dias, BOVA11 a favor) nos 30 ativos; REPIQUE_ENTRADA=0 volta ao E1
REPIQUE_MOV = float(os.getenv("REPIQUE_MOV", "3.0"))
