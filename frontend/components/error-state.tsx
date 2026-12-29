import { AlertTriangle } from "lucide-react";
import { ApiError } from "@/services/api";

/** Falha explícita: diz o que aconteceu e o que fazer. Nunca mostra dados de substituição. */
export function ErrorState({ error, title = "Não foi possível carregar os dados" }: { error: unknown; title?: string }) {
  const message = error instanceof ApiError ? error.message : "Ocorreu um erro inesperado ao consultar a API.";
  return (
    <div role="alert" className="flex gap-3 rounded-md border border-destructive/50 bg-surface p-5">
      <AlertTriangle aria-hidden className="mt-0.5 size-5 shrink-0 text-destructive" />
      <div>
        <h2 className="font-serif text-lg">{title}</h2>
        <p className="mt-1 text-sm text-muted-foreground">{message}</p>
        <p className="mt-2 text-sm text-muted-foreground">Recarregue a página em instantes. Se persistir, confirme que o backend e o banco estão ativos.</p>
      </div>
    </div>
  );
}
