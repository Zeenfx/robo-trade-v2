import os, sys, tempfile, json
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import config
import database, exportar, outcomes


def test_exportar_alertas_e_operacoes(monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", os.path.join(tempfile.mkdtemp(), "exp.db"))   # banco proprio: outros testes gravam alertas
    sig = {"price": 10.0, "stop": 9.0, "target": 12.0, "direction": "long"}
    opt = {"symbol": "PETRL100", "strike": 10.0, "expiration": "2026-12-18", "dte": 30, "delta": 0.5, "ask": 0.5}
    database.save_alert("2026-11-03", "PETR4", "long", "2026-11-03T10:21:00-03:00", {"signal": sig, "option": opt, "iv": {"iv_rank": 40, "iv_pct": 50}})
    database.save_alert("2026-11-04", "VALE3", "short", "2026-11-04T11:06:00-03:00", {"signal": dict(sig, direction="short"), "option": None})
    with database.conn() as c:
        c.execute(outcomes.SCHEMA.replace("\n", " "))
        c.execute("INSERT INTO outcomes VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", ("2026-11-03", "PETR4", "long", 10.0, 9.5, 11.2, 12.0, "alvo", 4, 20.0, 1, "média"))
    arqs = {n: (d, leg) for n, d, leg in exportar.arquivos()}
    txt = arqs["alertas.csv"][0].decode("utf-8-sig").splitlines()
    assert txt[0].startswith("data;hora;ativo;direcao;status;opcao")
    assert txt[1].split(";")[:6] == ["2026-11-03", "10:21", "PETR4", "CALL", "enviado", "PETRL100"]
    assert ";alvo;4;20,0;1;média" in txt[1]
    assert txt[2].split(";")[4] == "sem opcao"
    assert "enviados: 1" in arqs["alertas.csv"][1]
    assert "Placar dos alertas" in arqs["placar.txt"][0].decode()
    assert arqs["operacoes.csv"][0].decode("utf-8-sig").startswith("sem operacoes registradas")
