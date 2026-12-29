import type { ReactNode } from "react";

export function PageTitle({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <header className="mb-8">
      <h1 className="font-serif text-4xl font-normal sm:text-5xl">{title}</h1>
      {children && <p className="mt-2 max-w-prose text-muted-foreground">{children}</p>}
    </header>
  );
}
