import { useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router";
import { keys, useLogout } from "../api/hooks";
import { Logo } from "../components/Logo";
import { StoragePicker } from "../components/StoragePicker";

export function SetupStoragePage() {
  const navigate = useNavigate();
  const qc = useQueryClient();
  const logout = useLogout();

  return (
    <div className="flex min-h-full items-start justify-center p-4 sm:items-center">
      <div className="card my-8 w-full max-w-lg p-6">
        <div className="flex items-center justify-between">
          <Logo />
          <button className="text-sm text-stone-500 hover:text-stone-900" onClick={() => logout.mutate()}>
            Sign out
          </button>
        </div>
        <h1 className="mt-6 text-lg font-semibold">Connect your storage</h1>
        <p className="mb-6 text-sm text-stone-600">
          Strata keeps your files in a bucket you own. Your photos never pass through our servers — your browser
          uploads them straight to your bucket.
        </p>
        <StoragePicker
          onConnected={async (info) => {
            await qc.invalidateQueries({ queryKey: keys.me });
            navigate(info.cors_configured === false ? "/settings?cors=1" : "/", { replace: true });
          }}
        />
      </div>
    </div>
  );
}
