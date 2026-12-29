"""Exportação do backtesting: CSV (uma linha por carteira) e PDF (relatório). Os números vêm do resultado gravado."""
import csv
import io

from app.schemas.backtests import BacktestReport
from app.services.pool_export import _brl, _dec, _int, _latin1, _Pdf, _safe

CSV_COLUMNS = ["estrategia", "seed", "concursos", "jogos_por_concurso", "media_acertos_por_jogo", "taxa_quadra_ou_mais",
               "melhor_jogo_medio", "quadras", "quinas", "senas", "concursos_com_premio", "premios_nominais_quadra_quina",
               "acertos_sem_valor_registrado", "custo_total"]


def to_csv(data: BacktestReport) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow(CSV_COLUMNS)
    r = data.result
    for s in r["strategies"]:
        for x in s["runs"]:
            w.writerow([s["label"], x["seed"], r["data"]["n_contests"], data.parameters["n_games"], f"{x['mean_hits']:.6f}",
                        f"{x['quadra_rate']:.8f}", f"{x['best_hit']:.6f}", x["quadras"], x["quinas"], x["senas"],
                        x["contests_with_prize"], f"{x['prize_cents'] / 100:.2f}", x["unpriced_hits"], r["costs"]["total"]])
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def _signed(v: float, digits: int) -> str:
    text = _dec(abs(v), digits)
    return text if not text.strip("0,") else ("+" if v > 0 else "-") + text  # sem sinal quando arredonda para zero


def _p(v: float | None) -> str:
    return "n/d" if v is None else "< 0,001" if v < 0.001 else _dec(v, 3)


def _date(iso: str) -> str:
    return "/".join(reversed(iso.split("-")))


def to_pdf(data: BacktestReport) -> bytes:
    r, p = data.result, data.parameters
    d, ref = r["data"], r["reference"]
    pdf = _Pdf(format="A4")
    pdf.alias_nb_pages()
    pdf.set_margins(16, 16, 16)
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.add_page()
    width = pdf.w - pdf.l_margin - pdf.r_margin

    def h2(text: str) -> None:
        if pdf.will_page_break(30):
            pdf.add_page()
        pdf.ln(3)
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 7, _latin1(text), new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 9)

    def para(text: str) -> None:
        pdf.multi_cell(0, 4.8, _latin1(text), align="L", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(1)

    def table(head: list[str], rows: list[list[str]], widths: list[float]) -> None:
        total = sum(widths)
        with pdf.table(col_widths=tuple(width * x / total for x in widths), line_height=5,
                       text_align=("LEFT", *["RIGHT"] * (len(head) - 1))) as t:
            for cells in (head, *rows):
                row = t.row()
                for c in cells:
                    row.cell(_latin1(c))

    pdf.set_font("Helvetica", "B", 17)
    pdf.multi_cell(0, 8, _latin1(_safe(data.name)), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    para("Backtesting cronológico: descreve concursos passados e não prevê sorteios.")

    h2("Conclusão")
    para(data.conclusion)

    h2("O que foi simulado")
    table(["Parâmetro", "Valor"], [
        ["Concursos", f"{d['first_contest']} a {d['last_contest']} ({_int(d['n_contests'])}), de {_date(d['first_date'])} a {_date(d['last_date'])}"],
        ["Jogos por concurso", str(p["n_games"])],
        ["Preço da aposta (confirme na Caixa)", _brl(float(p["ticket_price"]))],
        ["Custo de uma carteira no período", _brl(float(r["costs"]["total"]))],
        ["Carteiras por estratégia (seeds)", str(p["seeds"])],
        ["Carteiras aleatórias de referência", str(p["reference_sims"])],
        ["Seed base", str(p["base_seed"])],
    ], [1, 1.6])

    h2("Média de acertos por jogo, contra a referência aleatória")
    table(["Estratégia", "Média", "Diferença", "IC de 95%", "p ajustado", "Menor dif. detectável"], [
        [s["label"], _dec(c["strategy"], 4), _signed(c["diff"], 4), f"{_signed(c['ci_low'], 4)} a {_signed(c['ci_high'], 4)}",
         _p(c.get("p_adjusted_bonferroni")), _dec(c["mde"], 4)]
        for s in r["strategies"] for c in [s["comparisons"]["mean_hits"]]], [1.5, 0.8, 1, 1.7, 1, 1.4])
    pdf.ln(1)
    para(f"Referência: {_dec(ref['across_sims']['mean_hits']['mean'], 4)}. Valor teórico: 0,6000. "
         "IC que inclui zero significa: sem diferença demonstrada.")

    h2("Quadra ou mais, por 10.000 jogos")
    table(["Estratégia", "Taxa", "Diferença", "IC de 95%", "p ajustado"], [
        [s["label"], _dec(c["strategy"] * 1e4), _signed(c["diff"] * 1e4, 2),
         f"{_signed(c['ci_low'] * 1e4, 2)} a {_signed(c['ci_high'] * 1e4, 2)}", _p(c.get("p_adjusted_bonferroni"))]
        for s in r["strategies"] for c in [s["comparisons"]["quadra_rate"]]], [1.5, 0.8, 1, 1.7, 1])
    pdf.ln(1)
    para(f"Valor teórico: {_dec(r['theory']['quadra_rate'] * 1e4)}." + (
        "" if r["quadra_testable"] else " Quadras esperadas de menos neste período para um teste confiável: sem valor-p."))

    h2("Resultado por carteira (média e desvio-padrão entre seeds)")

    def ms(x: dict, digits: int, div: float = 1) -> str:
        return f"{_dec(x['mean'] / div, digits)} ± {_dec(x['sd'] / div, digits)}"
    table(["Estratégia", "Quadras", "Quinas", "Senas", "Concursos premiados", "Prêmios nominais (R$)"], [
        [s["label"], ms(a["quadras"], 1), ms(a["quinas"], 2), ms(a["senas"], 2), ms(a["contests_with_prize"], 1),
         f"{_brl(a['prize_cents']['mean'] / 100)[3:]} ± {_brl(a['prize_cents']['sd'] / 100)[3:]}"]
        for s in r["strategies"] for a in [s["across_seeds"]]], [1.4, 1, 1, 1, 1.2, 1.9])

    h2("Como interpretar")
    for note in data.notes:
        if pdf.will_page_break(16):
            pdf.add_page()
        para("- " + note)
    pdf.set_font("Helvetica", "", 7)
    para(f"Dados (SHA-256): {d['sha256']}. Jogos (SHA-256): {r['games_sha256']}.")
    return bytes(pdf.output())
