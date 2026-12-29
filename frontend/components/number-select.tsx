import { pad2 } from "@/lib/format";
import { Button } from "@/components/ui/button";

export function NumberSelect({ name, value, action, extra }: { name: string; value: number; action: string; extra?: Record<string, string> }) {
  return (
    <form action={action} className="flex items-center gap-2 text-sm">
      {Object.entries(extra ?? {}).map(([k, v]) => (
        <input key={k} type="hidden" name={k} value={v} />
      ))}
      <label htmlFor={`sel-${name}`} className="text-muted-foreground">Dezena</label>
      <select
        id={`sel-${name}`}
        name={name}
        defaultValue={value}
        className="h-8 rounded-md border border-input bg-background px-2 tabular-nums"
      >
        {Array.from({ length: 60 }, (_, i) => i + 1).map((n) => (
          <option key={n} value={n}>{pad2(n)}</option>
        ))}
      </select>
      <Button type="submit" variant="outline" size="sm">Atualizar</Button>
    </form>
  );
}
