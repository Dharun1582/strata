import { Loader2, ShieldCheck } from "lucide-react";
import { useState, type FormEvent, type ReactNode } from "react";
import { useConnectS3 } from "../api/hooks";
import type { S3ConnectInput, StorageInfo } from "../api/types";

// Amazon S3 only for now. The API also accepts `endpoint_url` / `force_path_style`
// for S3-compatible services (R2, B2, ...) — expose them here when we support those.
const AWS_REGIONS = [
  "us-east-1", "us-east-2", "us-west-1", "us-west-2",
  "ap-south-1", "ap-south-2", "ap-southeast-1", "ap-southeast-2", "ap-northeast-1",
  "eu-west-1", "eu-west-2", "eu-central-1", "eu-north-1", "ca-central-1", "sa-east-1",
];

export function S3StorageForm({ onConnected }: { onConnected?: (info: StorageInfo) => void }) {
  const connect = useConnectS3();
  const [form, setForm] = useState<S3ConnectInput>({
    bucket: "",
    access_key_id: "",
    secret_access_key: "",
    region: "ap-south-1",
    endpoint_url: null,
    force_path_style: false,
  });
  const set = <K extends keyof S3ConnectInput>(k: K, v: S3ConnectInput[K]) => setForm((f) => ({ ...f, [k]: v }));

  const submit = (e: FormEvent) => {
    e.preventDefault();
    connect.mutate(form, { onSuccess: (info) => onConnected?.(info) });
  };

  return (
    <form onSubmit={submit} className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Bucket name">
          <input className="input font-mono" value={form.bucket} onChange={(e) => set("bucket", e.target.value)} placeholder="my-photos" required />
        </Field>
        <Field label="Region">
          <input className="input font-mono" list="aws-regions" value={form.region} onChange={(e) => set("region", e.target.value)} required />
          <datalist id="aws-regions">
            {AWS_REGIONS.map((r) => (
              <option key={r} value={r} />
            ))}
          </datalist>
        </Field>
      </div>

      <Field label="Access key ID">
        <input className="input font-mono" value={form.access_key_id} onChange={(e) => set("access_key_id", e.target.value)} placeholder="AKIA…" autoComplete="off" required />
      </Field>
      <Field label="Secret access key">
        <input
          className="input font-mono"
          type="password"
          value={form.secret_access_key}
          onChange={(e) => set("secret_access_key", e.target.value)}
          autoComplete="new-password"
          required
        />
      </Field>

      <p className="flex gap-2 rounded-lg bg-stone-100 p-3 text-xs text-stone-600">
        <ShieldCheck size={16} className="shrink-0" />
        Keys are encrypted before they're stored and are never sent back to your browser. Use an IAM user that can
        only access this one bucket.
      </p>

      {connect.error && <p className="text-sm text-red-600">{connect.error.message}</p>}

      <button className="btn btn-primary w-full" disabled={connect.isPending}>
        {connect.isPending && <Loader2 size={16} className="animate-spin" />}
        {connect.isPending ? "Testing connection…" : "Connect bucket"}
      </button>
    </form>
  );
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="block">
      <span className="label">{label}</span>
      {children}
    </label>
  );
}
