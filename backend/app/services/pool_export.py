"""Exportação de bolões: CSV (jogos) e PDF (relatório completo). Os números vêm do mesmo relatório do motor."""
import csv
import io
from datetime import datetime

from fpdf import FPDF
from fpdf.enums import TableCellFillMode

from app.optimizer.metrics import band_of
from app.schemas.pools import PoolGames

STRATEGY_LABEL = {"random": "Aleatória", "balanced": "Equilibrada", "diversified": "Diversificada",
                  "coverage": "Cobertura", "hybrid": "Híbrida"}
ALGORITHM_LABEL = {"random": "sorteio", "greedy": "guloso", "greedy_local": "guloso + busca local"}


def _safe(text: str) -> str:
    """Neutraliza fórmulas de planilha (CSV injection) e caracteres de controle."""
    text = "".join(ch for ch in text if ch.isprintable())
    return "'" + text if text[:1] in ("=", "+", "-", "@") else text


_PUNCT = str.maketrans({"\u2014": "-", "\u2013": "-", "\u2212": "-", "\u201c": '"', "\u201d": '"', "\u2018": "'",
                       "\u2019": "'", "\u2026": "...", "\u00a0": " "})


def _latin1(text: str) -> str:
    """A fonte Helvetica embutida cobre Latin-1: pontuação comum é convertida; o resto (ex.: emoji) vira '?'."""
    return text.translate(_PUNCT).encode("latin-1", "replace").decode("latin-1")


def to_csv(data: PoolGames) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow(["jogo", "d1", "d2", "d3", "d4", "d5", "d6", "pares", "impares", "soma", "faixas", "custo"])
    for g in data.games:
        faixas = len({band_of(n) for n in g.numbers})
        w.writerow([g.game_number, *[f"{n:02d}" for n in g.numbers], g.evens, g.odds, g.sum, faixas, f"{g.cost:.2f}"])
    return ("\ufeff" + buf.getvalue()).encode("utf-8")  # BOM: o Excel abre acentos corretamente


def _int(v: int) -> str:
    return f"{v:,}".replace(",", ".")


def _dec(v, digits=2) -> str:
    return f"{v:.{digits}f}".replace(".", ",")


def _brl(v) -> str:
    return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


class _Pdf(FPDF):
    def footer(self) -> None:
        self.set_y(-12)
        self.set_font("Helvetica", "", 8)
        self.set_text_color(110, 110, 110)
        self.cell(0, 5, "MegaSena Analytics - descreve resultados passados; não prevê sorteios.", align="L")
        self.set_x(-40)
        self.cell(0, 5, f"Página {self.page_no()} de {{nb}}", align="R")
        self.set_text_color(0, 0, 0)


def to_pdf(data: PoolGames) -> bytes:
    p, r = data.pool, data.report
    st = p.strategy
    pdf = _Pdf(format="A4")
    pdf.alias_nb_pages()
    pdf.set_margins(16, 16, 16)
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.add_page()
    width = pdf.w - pdf.l_margin - pdf.r_margin

    def h2(text: str) -> None:
        pdf.ln(3)
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 7, text, new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 10)

    def kv(rows: list[tuple[str, str]]) -> None:
        with pdf.table(col_widths=(55, width - 55), text_align=("LEFT", "LEFT"), first_row_as_headings=False,
                       borders_layout="HORIZONTAL_LINES", line_height=5.5) as t:
            for k, v in rows:
                row = t.row()
                pdf.set_font("Helvetica", "B", 10)
                row.cell(_latin1(k))
                pdf.set_font("Helvetica", "", 10)
                row.cell(_latin1(v))

    pdf.set_font("Helvetica", "B", 17)
    pdf.multi_cell(0, 8, _latin1(_safe(p.name)), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    pdf.cell(0, 5, f"Gerado em {datetime.now().strftime('%d/%m/%Y %H:%M')} - conjunto informal de apostas simples (não é Bolão CAIXA oficial)",
             new_x="LMARGIN", new_y="NEXT")

    h2("Orçamento")
    kv([
        ("Orçamento", _brl(p.total_budget)),
        ("Preço da aposta (hipotético)", _brl(p.ticket_price) + " - confirme o valor na Caixa antes de comprar"),
        ("Jogos", f"{p.games_count} jogos distintos"),
        ("Custo total", _brl(p.total_cost)),
        ("Saldo", _brl(p.balance)),
        ("Participantes", str(p.participant_count)),
    ])

    h2("Estratégia e parâmetros")
    profiles = ", ".join(f"{x['evens']}p/{6 - x['evens']}i (peso {x['weight']:g})" for x in st["profiles"]) or "sem controle de paridade"
    w = st["weights"]
    kv([
        ("Estratégia", STRATEGY_LABEL.get(st.get("strategy", "hybrid"), st.get("strategy", "hybrid"))),
        ("Método de busca", ALGORITHM_LABEL.get(st["algorithm"], st["algorithm"])),
        ("Seed", str(st["seed"])),
        ("Perfis de paridade", profiles),
        ("Faixas mínimas por jogo", str(st.get("min_bands", 0))),
        ("Pesos da pontuação", f"interseção máx. {w['max_overlap']:g}, média {w['mean_overlap']:g}, cobertura {w['coverage']:g}, "
                               f"equilíbrio {w['balance']:g}, pares {w.get('pair_coverage', 0):g}, interseção^2 {w.get('sq_overlap', 0):g}"),
    ])

    if r:
        h2("Indicadores de diversificação")
        kv([
            ("Dezenas cobertas", f"{r.coverage} de 60 (cada dezena aparece de {r.usage_min} a {r.usage_max} vezes; coef. de variação {_dec(r.usage_cv)})"),
            ("Pares distintos", f"{_int(r.pairs_covered)} de {_int(r.pairs_total)} (máximo possível com {r.n_games} jogos: {_int(r.pairs_max_possible)})"),
            ("Trios distintos", f"{_int(r.trios_covered)} de {_int(r.trios_total)} (máximo possível: {_int(r.trios_max_possible)})"),
            ("Combinações de 6 dezenas", f"{r.sixes_covered} de {_int(r.sixes_total)} (= jogos distintos)"),
            ("Sobreposição média", f"{_dec(r.mean_overlap, 3)} dezenas em comum por par de jogos"),
            ("Maior sobreposição", f"{r.max_overlap} {'dezena' if r.max_overlap == 1 else 'dezenas'} em comum"),
            ("Distância de Hamming", f"mínima {r.min_hamming}, média {_dec(r.mean_hamming)} (= 2 x (6 - dezenas em comum))"),
            ("Paridade", "; ".join(f"{k}: {v}" for k, v in r.parity_profiles.items())),
            ("Faixas de dez", "; ".join(f"{i * 10 + 1:02d}-{i * 10 + 10:02d}: {v}" for i, v in enumerate(r.band_usage))),
        ])
        h2("Uso de cada dezena (vezes em que aparece nos jogos)")
        pdf.set_font("Helvetica", "", 9)
        with pdf.table(col_widths=[width / 10] * 10, text_align="CENTER", first_row_as_headings=False,
                       borders_layout="ALL", line_height=5.5, cell_fill_mode=TableCellFillMode.NONE) as t:
            for start in range(0, 60, 10):
                row = t.row()
                for i in range(start, start + 10):
                    row.cell(f"{i + 1:02d}: {r.usage[i]}")
        pdf.set_font("Helvetica", "", 10)

    h2("Participantes e cotas")
    with pdf.table(col_widths=(width - 70, 40, 30), text_align=("LEFT", "RIGHT", "RIGHT"), line_height=5.5) as t:
        head = t.row()
        for c in ("Participante", "Cota", "Parte"):
            head.cell(c)
        for part in p.participants:
            row = t.row()
            row.cell(_latin1(_safe(part.name)))
            row.cell(_brl(part.contribution))
            row.cell(f"{_dec(part.share_percentage)}%")

    h2("Jogos")
    pdf.set_font("Helvetica", "", 8)
    pdf.cell(0, 4, "Fx. = faixas de dez distintas tocadas pelo jogo (01-10, 11-20, ..., 51-60).", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    with pdf.table(col_widths=(16, width - 16 - 34 - 18 - 14, 34, 18, 14), text_align=("RIGHT", "LEFT", "CENTER", "RIGHT", "RIGHT"),
                   line_height=5.0) as t:
        head = t.row()
        for c in ("Jogo", "Dezenas", "Pares/ímpares", "Soma", "Fx."):
            head.cell(c)
        for g in data.games:
            row = t.row()
            row.cell(str(g.game_number))
            row.cell("   ".join(f"{n:02d}" for n in g.numbers))
            row.cell(f"{g.evens}/{g.odds}")
            row.cell(str(g.sum))
            row.cell(str(len({band_of(n) for n in g.numbers})))

    if pdf.will_page_break(62):   # mantém o bloco de avisos inteiro na mesma página (sem linhas órfãs)
        pdf.add_page()
    h2("Como interpretar")
    pdf.set_font("Helvetica", "", 9)
    for note in data.notes:
        pdf.multi_cell(0, 4.8, _latin1("- " + note), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(1)
    return bytes(pdf.output())
