"use client";

import { Button } from "@/components/ui/button";

/** Rede de segurança para falhas não previstas na renderização (erros da API já têm tratamento próprio). */
export default function GlobalError({ reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-10 sm:px-6">
      <div role="alert" className="rounded-md border border-destructive/50 bg-surface p-5">
        <h1 className="font-serif text-2xl">Algo deu errado nesta página</h1>
        <p className="mt-2 text-sm text-muted-foreground">Nenhum dado foi alterado. Tente carregar de novo; se persistir, confirme que o backend está ativo.</p>
        <Button className="mt-4" onClick={reset}>Tentar de novo</Button>
      </div>
    </div>
  );
}
