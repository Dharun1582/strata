import { Check, Loader2, X } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { useNavigate } from "react-router";
import { api } from "../api/client";
import { useMe, useSetUsername } from "../api/hooks";
import type { UsernameAvailability } from "../api/types";
import { Logo } from "../components/Logo";

export function OnboardingPage() {
  const me = useMe();
  const setUsername = useSetUsername();
  const navigate = useNavigate();
  const [value, setValue] = useState("");
  const [check, setCheck] = useState<UsernameAvailability | null>(null);
  const [checking, setChecking] = useState(false);

  useEffect(() => {
    if (me.data?.suggested_username && !value) setValue(me.data.suggested_username);
  }, [me.data?.suggested_username]);

  useEffect(() => {
    if (!value) return setCheck(null);
    setChecking(true);
    const t = setTimeout(async () => {
      try {
        setCheck(await api<UsernameAvailability>(`/me/username-available?username=${encodeURIComponent(value)}`));
      } finally {
        setChecking(false);
      }
    }, 300);
    return () => clearTimeout(t);
  }, [value]);

  const submit = (e: FormEvent) => {
    e.preventDefault();
    setUsername.mutate(value, { onSuccess: () => navigate("/setup", { replace: true }) });
  };

  return (
    <div className="flex min-h-full items-center justify-center p-4">
      <form onSubmit={submit} className="card w-full max-w-sm p-6">
        <Logo />
        <h1 className="mt-6 text-lg font-semibold">Pick a username</h1>
        <p className="mb-5 text-sm text-stone-600">
          Signed in as {me.data?.email}. Your username will appear on pages you share later.
        </p>
        <label className="label" htmlFor="username">
          Username
        </label>
        <div className="relative">
          <span className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-sm text-stone-400">@</span>
          <input
            id="username"
            className="input pl-7"
            value={value}
            onChange={(e) => setValue(e.target.value.toLowerCase())}
            autoFocus
            maxLength={30}
            autoComplete="off"
          />
          <span className="absolute top-1/2 right-3 -translate-y-1/2">
            {checking ? (
              <Loader2 size={16} className="animate-spin text-stone-400" />
            ) : check?.available ? (
              <Check size={16} className="text-emerald-600" />
            ) : check ? (
              <X size={16} className="text-red-600" />
            ) : null}
          </span>
        </div>
        <p className="mt-1.5 min-h-5 text-xs text-stone-500">
          {check && !check.available ? (
            <span className="text-red-600">{check.reason}</span>
          ) : (
            "Lowercase letters, numbers and underscores."
          )}
        </p>
        {setUsername.error && <p className="mt-2 text-sm text-red-600">{setUsername.error.message}</p>}
        <button className="btn btn-primary mt-4 w-full" disabled={!check?.available || checking || setUsername.isPending}>
          Continue
        </button>
      </form>
    </div>
  );
}
