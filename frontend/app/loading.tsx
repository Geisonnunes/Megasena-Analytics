import { Skeleton } from "@/components/ui/skeleton";

export default function Loading() {
  return (
    <div role="status" aria-live="polite" className="mx-auto w-full max-w-6xl px-4 py-10 sm:px-6">
      <span className="sr-only">Carregando…</span>
      <Skeleton className="h-10 w-56" />
      <Skeleton className="mt-4 h-5 w-96 max-w-full" />
      <Skeleton className="mt-8 h-56 w-full" />
      <Skeleton className="mt-6 h-72 w-full" />
    </div>
  );
}
