import { AlertTriangle, CheckCircle2, Loader2, XCircle } from "lucide-react";
import type { SyncHealth, SyncRun } from "@/types/api";
import { formatDateTime, formatInt } from "@/lib/format";

const STATUS: Record<SyncRun["status"], { label: string; Icon: typeof CheckCircle2; tone: string }> = {
  success: { label: "Concluída", Icon: CheckCircle2, tone: "text-[#0aac23]" },
  partial: { label: "Parcial", Icon: AlertTriangle, tone: "text-[#fbb315]" },
  failed: { label: "Falhou", Icon: XCircle, tone: "text-[#dc3c3d]" },
  running: { label: "Em andamento", Icon: Loader2, tone: "text-muted-foreground" },
};

export function SyncPanel({ health }: { health: SyncHealth }) {
  const run = health.last_run;
  const st = run ? STATUS[run.status] : null;
  const stale = health.behind_remote;
  return (
    <section aria-label="Estado da sincronização" className="rounded-md border border-border bg-surface p-5">
      <h2 className="font-serif text-xl">Sincronização</h2>
      {!run || !st ? (
        <p className="mt-2 text-sm text-muted-foreground">Nenhuma sincronização registrada. Execute o import do histórico no backend.</p>
      ) : (
        <>
          <p className={`mt-2 flex items-center gap-2 font-medium ${st.tone}`}>
            <st.Icon aria-hidden className={`size-4 ${run.status === "running" ? "animate-spin" : ""}`} />
            <span>{st.label}</span>
          </p>
          <dl className="mt-3 space-y-1.5 text-sm">
            <Row k="Última execução" v={run.finished_at ? formatDateTime(run.finished_at) : "em andamento"} />
            <Row k="Concursos na base" v={formatInt(health.total_contests)} />
            <Row k="Último na fonte" v={health.remote_latest ? `#${health.remote_latest}` : "n/d"} />
            <Row
              k="Base atualizada"
              v={stale ? `Defasada (base em #${health.latest_contest})` : "Sim"}
            />
            <Row k="Erros em aberto" v={formatInt(health.open_errors)} />
            <Row k="Avisos em aberto" v={formatInt(health.open_warnings)} />
          </dl>
          {run.message && <p className="mt-3 text-sm text-muted-foreground">{run.message}</p>}
          {health.open_warnings > 0 && health.open_errors === 0 && (
            <p className="mt-3 text-sm text-muted-foreground">
              Os avisos registram campos sanitizados no JSON bruto de concursos recentes; as dezenas e a premiação não são afetadas.
            </p>
          )}
        </>
      )}
    </section>
  );
}

function Row({ k, v }: { k: string; v: string }) {
  return (
    <div className="flex justify-between gap-4">
      <dt className="text-muted-foreground">{k}</dt>
      <dd className="text-right tabular-nums">{v}</dd>
    </div>
  );
}
