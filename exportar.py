"""Comando 'exportar' (so leitura): manda pelo Telegram os dados gravados no banco em arquivos CSV (abrem no Excel).
alertas.csv: todo alerta de rompimento gravado (enviado ou so registrado), com a opcao sugerida e o resultado do placar.
operacoes.csv: as operacoes registradas com 'comprei' / 'vendi'.
placar.txt: o mesmo texto do comando 'placar'."""
import csv, io, json, logging
import database

log = logging.getLogger("exp")

COLS_ALERTAS = ["data", "hora", "ativo", "direcao", "status", "opcao", "strike", "vencimento", "dias_venc", "delta", "ask_opcao",
                "preco_acao", "stop_sinal", "alvo_sinal", "saida_placar", "parcial_placar", "alvo_placar", "iv_rank", "iv_pct",
                "resultado", "dias", "movimento_acao_pct", "chegou_metade", "iv_etiqueta"]


def _status(p):
    if not p.get("option"): return "sem opcao"
    if p.get("ruim"): return "RUIM"
    if p.get("bloq_mercado"): return "mercado"
    if p.get("pausado"): return "put pausado"
    return "enviado"


def _num(x):
    """Numero com virgula decimal (Excel em portugues)."""
    return "" if x is None else str(x).replace(".", ",")


def alertas_rows():
    with database.conn() as c:
        al = c.execute("SELECT date, ticker, direction, ts, payload FROM alerts ORDER BY date, ts").fetchall()
        try:
            out = {(r["date"], r["ticker"], r["direction"]): dict(r) for r in c.execute("SELECT * FROM outcomes").fetchall()}
        except Exception:
            out = {}
    rows = []
    for r in al:
        try:
            p = json.loads(r["payload"] or "{}")
        except Exception:
            p = {}
        o, s, iv = p.get("option") or {}, p.get("signal") or {}, p.get("iv") or {}
        z = out.get((r["date"], r["ticker"], r["direction"])) or {}
        rows.append([r["date"], (r["ts"] or "")[11:16], r["ticker"], "CALL" if r["direction"] == "long" else "PUT", _status(p),
                     o.get("symbol", ""), _num(o.get("strike")), o.get("expiration", ""), _num(o.get("dte")), _num(o.get("delta")), _num(o.get("ask")),
                     _num(s.get("price")), _num(s.get("stop")), _num(s.get("target")), _num(z.get("stop")), _num(z.get("partial")), _num(z.get("target")),
                     _num(iv.get("iv_rank")), _num(iv.get("iv_pct")),
                     z.get("result") or ("aberto" if o else ""), _num(z.get("days")), _num(z.get("move_pct")), _num(z.get("partial_hit")), z.get("iv_word", "")])
    return rows


def operacoes_rows():
    with database.conn() as c:
        try:
            cur = c.execute("SELECT * FROM positions ORDER BY id")
        except Exception:
            return [], []
        cols = [d[0] for d in cur.description]
        return cols, [[_num(v) if isinstance(v, float) else ("" if v is None else v) for v in r] for r in cur.fetchall()]


def _csv(header, rows):
    b = io.StringIO()
    w = csv.writer(b, delimiter=";")
    w.writerow(header)
    w.writerows(rows)
    return b.getvalue().encode("utf-8-sig")   # BOM: o Excel reconhece os acentos


def arquivos():
    """Lista de (nome, bytes, legenda)."""
    al = alertas_rows()
    oc, op = operacoes_rows()
    try:
        import outcomes
        placar = outcomes.relatorio()
    except Exception as e:
        log.exception("exportar: placar")
        placar = f"Placar indisponivel: {type(e).__name__}"
    return [("alertas.csv", _csv(COLS_ALERTAS, al), f"Alertas gravados: {len(al)} (enviados: {sum(1 for r in al if r[4] == 'enviado')})"),
            ("operacoes.csv", _csv(oc or ["sem operacoes registradas"], op), f"Operações registradas (comprei/vendi): {len(op)}"),
            ("placar.txt", placar.encode("utf-8"), "Placar (mesmo texto do comando placar)")]
