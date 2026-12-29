import { pad2 } from "@/lib/format";
import { cn } from "@/lib/utils";

/** As seis dezenas em tipografia de display (a fonte serifada deixa os numerais legíveis e sóbrios). */
export function DrawNumbers({ numbers, size = "lg", className, highlight, label = "Dezenas sorteadas" }: { numbers: number[]; size?: "sm" | "lg"; className?: string; highlight?: number; label?: string }) {
  return (
    <ol
      aria-label={`${label}: ${numbers.map(pad2).join(", ")}`}
      className={cn("flex flex-wrap items-baseline", size === "lg" ? "gap-x-5 gap-y-2 sm:gap-x-8" : "gap-x-2.5", className)}
    >
      {numbers.map((n) => (
        <li
          key={n}
          className={cn(
            "font-serif font-normal tabular-nums leading-none",
            size === "lg" ? "text-5xl sm:text-6xl" : "text-lg text-foreground",
            highlight === n && "text-gold underline decoration-gold/60 underline-offset-4",
          )}
        >
          {pad2(n)}
        </li>
      ))}
    </ol>
  );
}
