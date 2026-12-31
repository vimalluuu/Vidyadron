import { useText } from "@/app/Locale";
import { useMutation } from "@tanstack/react-query";
import { api, ApiError } from "../api";

export function GuardianCode() {
  const tr = useText();
  return <label className="grid gap-2 text-sm font-semibold">
    {tr("Parent or guardian code")}
    <input className="field max-w-52" name="guardian" required inputMode="numeric" pattern="[0-9]{6}"
      autoComplete="one-time-code" maxLength={6} placeholder={tr("Six digits")} />
  </label>;
}

export default function SharingControl({path, label, checked, refresh}: {
  path: string; label: string; checked?: boolean; refresh: () => Promise<unknown>;
}) {
  const tr = useText();
  const change = useMutation({
    mutationFn: (code?: string) => api(path, {
      method: checked === undefined ? "POST" : "PUT",
      headers: code ? {"X-Guardian-Code":code} : {},
    }),
    onSuccess: refresh,
  });
  const waiting = change.error instanceof ApiError && change.error.status === 428;
  return <div className="space-y-3 text-sm">
    {checked === undefined
      ? <button className="btn" disabled={change.isPending || waiting} onClick={()=>change.mutate(undefined)}>{label}</button>
      : <label className="flex items-start gap-2 leading-6">
        <input type="checkbox" className="mt-1" checked={checked} disabled={change.isPending || waiting}
          onChange={()=>change.mutate(undefined)} />{label}
      </label>}
    {change.error && <p className={waiting?"sub":"text-red-700"} role="alert">{tr(change.error.message)}</p>}
    {waiting && <form className="flex flex-wrap items-end gap-2" onSubmit={e=>{
      e.preventDefault();
      change.mutate(String(new FormData(e.currentTarget).get("guardian")));
    }}>
      <GuardianCode />
      <button className="btn">{tr("Approve")}</button>
      <button type="button" className="btn-outline" onClick={()=>change.reset()}>{tr("Cancel")}</button>
    </form>}
  </div>;
}
