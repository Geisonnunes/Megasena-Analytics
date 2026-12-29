import type { FrequencyRow } from "@/types/api";
import { LEGEND_STOPS, divergingColor, textOn } from "@/lib/scale";
import { describeDeviation } from "@/lib/interpret";
import { formatDecimal, formatInt, formatPercent, formatSigned, pad2 } from "@/lib/format";

/**
 * Mapa de desvios no formato do volante (6 linhas × 10 colunas, 01–60).
 * Cor = desvio-padrão em relação à frequência esperada (10% dos concursos), calculado no backend.
 */
export function Volante({ items }: { items: FrequencyRow[] }) {
  const maxAbs = Math.max(...items.map((i) => Math.abs(i.z_score)));
  return (
    <figure>
      <ol className="grid grid-cols-10 gap-[3px] sm:gap-1" aria-label="Desvio de cada dezena em relação à frequência esperada">
        {items.map((it) => (
          <li
            key={it.number}
            tabIndex={0}
            aria-label={`Dezena ${pad2(it.number)}: ${formatInt(it.occurrences)} ocorrências, ${formatSigned(it.z_score)} desvios-padrão, ${describeDeviation(it.z_score)}`}
            className="group relative flex aspect-square min-h-8 flex-col items-center justify-center rounded-[3px] outline-offset-2"
            style={{ background: divergingColor(it.z_score), color: textOn(it.z_score) }}
          >
            <span className="font-serif text-base leading-none sm:text-xl">{pad2(it.number)}</span>
            <span className="mt-0.5 hidden text-xs font-medium leading-none sm:block">{formatSigned(it.z_score)}</span>
            <span
              role="tooltip"
              className="pointer-events-none absolute bottom-full left-1/2 z-10 mb-1.5 hidden w-48 -translate-x-1/2 rounded-md border border-border bg-popover px-3 py-2 text-left text-sm text-popover-foreground group-hover:block group-focus-visible:block"
            >
              <span className="block font-medium">Dezena {pad2(it.number)}</span>
              <span className="block text-muted-foreground">
                {formatInt(it.occurrences)} ocorrências ({formatPercent(it.relative_frequency, 2)})
              </span>
              <span className="block text-muted-foreground">
                Esperado: {formatDecimal(it.expected_occurrences, 1)}
              </span>
              <span className="block">
                {formatSigned(it.z_score)} desvios-padrão, {describeDeviation(it.z_score)}
              </span>
            </span>
          </li>
        ))}
      </ol>
      <figcaption className="mt-4 space-y-2 text-sm text-muted-foreground">
        <div className="flex items-center gap-3" aria-hidden>
          <span className="shrink-0">Abaixo do esperado</span>
          <span className="flex flex-1 gap-0.5">
            {LEGEND_STOPS.map((z) => (
              <span key={z} className="h-3 flex-1 rounded-[2px]" style={{ background: divergingColor(z) }} />
            ))}
          </span>
          <span className="shrink-0">Acima</span>
        </div>
        <p>
          Cada célula é uma dezena, na ordem do volante. A cor mostra quantos desvios-padrão a frequência
          histórica se afasta do esperado ao acaso (10% dos concursos). O maior desvio é de{" "}
          {formatDecimal(maxAbs, 1)}: pequeno em termos absolutos e sem valor de previsão.
        </p>
      </figcaption>
    </figure>
  );
}
