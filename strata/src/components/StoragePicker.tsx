import { ChevronLeft, ChevronRight, Loader2 } from "lucide-react";
import { useState, type ComponentType } from "react";
import { useStorageBackends } from "../api/hooks";
import type { StorageBackend, StorageBackendOption, StorageInfo } from "../api/types";
import { S3StorageForm } from "./S3StorageForm";
import { BucketIcon } from "./StorageIcons";

interface FormProps {
  onConnected?: (info: StorageInfo) => void;
}

/**
 * The connect form and icon for each storage backend. To add one, build its form
 * and add it here; the list itself comes from the API (`GET /api/storage/backends`),
 * so a backend only shows up once both sides support it.
 *
 * Icon is any component: to use a provider's official icon instead, put the file in
 * `strata/public/` and use e.g. `() => <img src="/s3.svg" alt="" className="size-10" />`.
 */
const BACKENDS: Record<StorageBackend, { Form: ComponentType<FormProps>; Icon: ComponentType }> = {
  s3: { Form: S3StorageForm, Icon: BucketIcon },
};

interface Props extends FormProps {
  /** Open this backend's form straight away (e.g. the one already connected). */
  initial?: StorageBackend | null;
}

export function StoragePicker({ initial = null, onConnected }: Props) {
  const backends = useStorageBackends();
  const [chosen, setChosen] = useState<StorageBackend | null>(initial);
  const options = (backends.data ?? []).filter((b) => b.id in BACKENDS);
  const current = options.find((b) => b.id === chosen);

  if (backends.isPending) return <Loader2 className="mx-auto animate-spin text-stone-400" />;
  if (backends.error) return <p className="text-sm text-red-600">{backends.error.message}</p>;

  if (current) {
    const { Form, Icon } = BACKENDS[current.id];
    return (
      <div>
        <button
          type="button"
          className="-ml-1 mb-3 inline-flex items-center gap-1 rounded px-1 text-sm text-stone-500 hover:text-stone-900"
          onClick={() => setChosen(null)}
        >
          <ChevronLeft size={16} /> All storage options
        </button>
        <div className="mb-5 flex items-center gap-3">
          <Icon />
          <h2 className="font-medium">Connect {current.name}</h2>
        </div>
        <Form onConnected={onConnected} />
      </div>
    );
  }

  return (
    <div>
      <h2 className="mb-3 text-sm font-medium text-stone-700">Where do you want to keep your files?</h2>
      <ul className="space-y-2" aria-label="Storage options">
        {options.map((b) => (
          <li key={b.id}>
            <Option backend={b} onChoose={() => setChosen(b.id)} />
          </li>
        ))}
      </ul>
      <p className="mt-4 text-xs text-stone-500">More storage options are on the way.</p>
    </div>
  );
}

function Option({ backend, onChoose }: { backend: StorageBackendOption; onChoose: () => void }) {
  const { Icon } = BACKENDS[backend.id];
  return (
    <button
      type="button"
      onClick={onChoose}
      className="flex w-full items-center gap-3 rounded-xl border border-stone-200 bg-surface p-4 text-left transition hover:border-stone-400 hover:bg-stone-50 focus-visible:outline-2 focus-visible:outline-stone-900"
    >
      <Icon />
      <span className="min-w-0 flex-1">
        <span className="block font-medium">{backend.name}</span>
        <span className="block text-sm text-stone-600">{backend.description}</span>
      </span>
      <ChevronRight size={18} className="shrink-0 text-stone-400" />
    </button>
  );
}
