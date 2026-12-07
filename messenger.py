"""Telegram."""
import html, logging, requests
from datetime import datetime
import config

log = logging.getLogger("tg")

MAX_LEN = 3800   # limite do Telegram e 4096; folga para o HTML

def send(text):
    """Envia; textos longos sao divididos em partes (por linha) para o Telegram nao recusar."""
    if len(text) <= MAX_LEN:
        return _send_one(text)
    parts, cur = [], ""
    for line in text.split("\n"):
        if cur and len(cur) + len(line) + 1 > MAX_LEN:
            parts.append(cur); cur = line
        else:
            cur = f"{cur}\n{line}" if cur else line
    if cur:
        parts.append(cur)
    ok = True
    for p in parts:
        ok = _send_one(p) and ok
    return ok

def _send_one(text):
    if config.DRY_RUN or not (config.TELEGRAM_BOT_TOKEN and config.TELEGRAM_CHAT_ID):
        log.info("[DRY_RUN] %s", text)
        return False
    r = requests.post(f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/sendMessage",
                      json={"chat_id": config.TELEGRAM_CHAT_ID, "text": text, "parse_mode": "HTML", "disable_web_page_preview": True}, timeout=20)
    if r.status_code == 400 and "parse" in r.text.lower():
        # HTML invalido (ex.: sinal '<' no texto): reenvia como texto puro para a mensagem nao se perder
        log.warning("Telegram recusou o HTML; reenviando como texto puro: %s", r.text[:120])
        import re
        plain = re.sub(r"<[^>]+>", "", text)
        r = requests.post(f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/sendMessage",
                          json={"chat_id": config.TELEGRAM_CHAT_ID, "text": html.unescape(plain), "disable_web_page_preview": True}, timeout=20)
    if r.status_code != 200:
        dica = " (token do Telegram invalido ou incompleto: confira a variavel TELEGRAM_TOKEN)" if r.status_code in (401, 404) else ""
        log.error("Telegram %s %s%s", r.status_code, r.text[:200], dica)
        return False
    return True

def send_document(filename, data, caption=""):
    """Envia um arquivo (bytes) pelo Telegram. Retorna True se o Telegram aceitou."""
    if config.DRY_RUN or not (config.TELEGRAM_BOT_TOKEN and config.TELEGRAM_CHAT_ID):
        log.info("[DRY_RUN] arquivo %s (%d bytes) %s", filename, len(data), caption)
        return False
    r = requests.post(f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/sendDocument",
                      data={"chat_id": config.TELEGRAM_CHAT_ID, "caption": caption[:1000]}, files={"document": (filename, data)}, timeout=60)
    if r.status_code != 200:
        log.error("Telegram arquivo %s %s", r.status_code, r.text[:200])
        return False
    return True

def fmt(x, n=2): return f"{x:,.{n}f}".replace(",", "X").replace(".", ",").replace("X", ".")

def _dm(iso):
    """2026-11-19 -> 19/11"""
    try:
        return f"{iso[8:10]}/{iso[5:7]}"
    except Exception:
        return str(iso)

def _empate(sig, opt):
    """Empate da opcao (strike +/- preco) e quanto o alvo do ativo anda. Retorna (empate_pct, alvo_pct, alvo_cobre_empate), em % na direcao da operacao."""
    long_ = sig.direction == "long"
    be = opt["strike"] + opt["ask"] if long_ else opt["strike"] - opt["ask"]
    need = (be / sig.price - 1) * 100 if long_ else (1 - be / sig.price) * 100
    alvo = (sig.target / sig.price - 1) * 100 if long_ else (1 - sig.target / sig.price) * 100
    return need, alvo, alvo >= need

def estimar_preco(sig, opt):
    """Opcao so com ultimo negocio: reestima o preco com a cotacao atual da acao (Black-Scholes, IV da brapi ou implicita no ultimo negocio).
    Retorna o preco estimado ou None se nao der para estimar."""
    from math import log, sqrt, exp
    from statistics import NormalDist
    cdf = NormalDist().cdf
    call = sig.direction == "long"
    K, T, r, last = opt["strike"], max(opt.get("dte") or 0, 1) / 365.0, config.RISK_FREE, opt["ask"]
    def bs(S, v):
        d1 = (log(S / K) + (r + v * v / 2) * T) / (v * sqrt(T)); d2 = d1 - v * sqrt(T)
        return S * cdf(d1) - K * exp(-r * T) * cdf(d2) if call else K * exp(-r * T) * cdf(-d2) - S * cdf(-d1)
    try:
        v = opt.get("iv")
        if v and v > 3: v = v / 100.0
        if not v or not (0.05 <= v <= 3):
            S0 = opt.get("spot_ref")
            if not S0: return None
            lo, hi = 0.05, 3.0
            for _ in range(60):
                mid = (lo + hi) / 2
                if bs(S0, mid) > last: hi = mid
                else: lo = mid
            v = (lo + hi) / 2
        est = bs(sig.price, v)
        intr = max(sig.price - K, 0) if call else max(K - sig.price, 0)
        est = max(est, intr)
        return round(est, 2) if est > 0 else None
    except Exception:
        return None

def _iv_word(rank, pct):
    import iv_filter
    return iv_filter.iv_tag(rank, pct).split(" ", 1)[1]    # barata | média | cara

def _quantidade(sig, opt, teto, stop, today):
    """Quantidade (multiplo de 100) em que a perda estimada no 'Sair se' fica dentro de MAX_LOSS_TRADE. Usa o teto de compra (hipotese mais cara)."""
    try:
        import positions
        call = sig.direction == "long"
        T = max((datetime.strptime(opt["expiration"], "%Y-%m-%d").date() - today).days, 1) / 365.0
        iv = positions.implied_vol(call, teto, sig.price, opt["strike"], T)
        q = dict(direction=sig.direction, strike=opt["strike"], expiration=opt["expiration"], iv=iv)
        perda = teto - positions.est_option(q, stop, positions.add_pregoes(today, 1))
        if perda <= 0.005:
            return None
        n = int(config.MAX_LOSS_TRADE / perda // 100 * 100)
        if n < 100:
            return f"Quantidade: 100 · perda no 'Sair se' ~R$ {fmt(perda * 100, 0)} (acima de R$ {fmt(config.MAX_LOSS_TRADE, 0)})"
        return f"Quantidade: até {n} · perda no 'Sair se' ~R$ {fmt(n * perda, 0)}"
    except Exception:
        return None


def alert_msg(sig, iv, opt, opt_err, today=None, ibov=None, carteira=None, mercado=None):
    """Mensagem enxuta para celular: opcao, compra ate, alvo e stop (nivel da acao), prazo e veredito (BOM / NEUTRO / RUIM)."""
    long_ = sig.direction == "long"
    ivw = _iv_word(iv["iv_rank"], iv["iv_pct"])
    L = [f"{'🟢' if long_ else '🔴'} <b>{'CALL' if long_ else 'PUT'} · {sig.ticker}</b>"]
    ext = abs(sig.price - sig.level) / sig.level * 100 if sig.level else 0
    if ext > config.LATE_PCT:
        L.append(f"⚠️ Já andou {fmt(ext,1)}% além do nível")
    if ibov is not None and abs(ibov) >= config.IBOV_ALERT_PCT:
        L.append(f"⚠️ Dia atípico: Ibovespa {fmt(ibov,1)}%. Preço da opção pode estar defasado")
    n_ab = (carteira or {}).get(sig.direction, 0)
    if n_ab:
        L.append(f"⚠️ Você já tem {n_ab} {'call' if long_ and n_ab == 1 else 'calls' if long_ else 'put' if n_ab == 1 else 'puts'} aberto{'' if n_ab == 1 else 's'}")
    if today:
        try:
            import balancos, positions
            b = balancos.texto(sig.ticker, today, positions.add_pregoes(today, config.TIME_EXIT_DAYS))
            if b: L.append(b)
        except Exception:
            pass
    if not opt:
        L += ["", "<b>⚠️ SEM OPÇÃO</b>", f"{html.escape(str(opt_err)).capitalize() if opt_err else 'Nenhuma opção líquida'}. IV {ivw}."]
        return "\n".join(L)
    teto, aviso = opt["ask"], ""
    # os precos da brapi sao do fechamento de ontem: recalcula com a cotacao atual da acao (topo da faixa = hipotese mais cara)
    est = estimar_preco(sig, opt)
    if est:
        teto = round(est * (1.3 if opt.get("last_only") else 1.1), 2)
        opt = dict(opt, ask=teto, bid=teto, max_loss_per_lot=teto * opt.get("lot", config.OPTION_LOT))
        aviso = " (confira o ask)"
    else:
        aviso = " (preço de ontem, confira o ask)"
    stop = round(sig.price + 0.5 * (sig.stop - sig.price), 2)          # mesmo stop que o acompanhamento de posicao usa
    L += [f"Opção: <code>{opt['symbol']}</code> · strike {fmt(opt['strike'])} · {_dm(opt['expiration'])}", "",
          f"Compra: até ~{fmt(teto)}{aviso}",
          f"Alvo: ação a {fmt(sig.target)}", f"Sair se: ação {'abaixo de' if long_ else 'acima de'} {fmt(stop)}"]
    if today:
        import positions
        L.append(f"Prazo: {positions.add_pregoes(today, config.TIME_EXIT_DAYS).strftime('%d/%m')}")
        q = _quantidade(sig, opt, teto, stop, today)
        if q: L.append(q)
    if mercado is not None:   # BOVA11 no sentido do sinal: positivo = mercado a favor
        L.append(f"Mercado: BOVA11 {'+' if mercado >= 0 else '−'}{fmt(abs(mercado), 1)}% no sentido do sinal ({'a favor' if mercado > 0 else 'contra'})")
    _, _, covers = _empate(sig, opt)
    bom_iv = ivw != "cara"
    tag = "✅ BOM" if covers and bom_iv else ("❌ RUIM" if not covers and not bom_iv else "⚠️ NEUTRO")
    L += ["", f"<b>{tag}</b> · IV {ivw}"]
    return "\n".join(L)
