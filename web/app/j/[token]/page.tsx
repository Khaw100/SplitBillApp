"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { fmtRp } from "@/lib/api";
import { Avatar, Check, Logo, Spinner } from "@/lib/ui";

type Person = {
  name: string;
  chosen: boolean;
  total: number;
  paid: boolean;
  pending: boolean;
};

type JoinData = {
  title: string;
  currency: string;
  total: number;
  host: { name: string; is_owner: boolean };
  participants: Person[];
};

export default function JoinPage() {
  const { token } = useParams<{ token: string }>();
  const router = useRouter();
  const [data, setData] = useState<JoinData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [opening, setOpening] = useState<string | null>(null);

  useEffect(() => {
    if (!token) return;
    fetch(`/api/join/${token}`)
      .then(async (r) => {
        if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || "Invalid link");
        return r.json();
      })
      .then(setData)
      .catch((e) => setError(e.message));
  }, [token]);

  const pick = async (name: string) => {
    setOpening(name);
    setError(null);
    try {
      const r = await fetch(`/api/join/${token}/pick`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name }),
      });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(d.detail || "Couldn't open your list");
      router.push(d.url);
    } catch (e: any) {
      setError(e.message);
      setOpening(null);
    }
  };

  if (error && !data) {
    return (
      <main className="page flex min-h-[70vh] flex-col items-center justify-center text-center">
        <Logo />
        <p className="mt-4 text-sm text-zinc-400">{error}</p>
        <p className="mt-1 text-xs text-zinc-600">Ask the host for a fresh link.</p>
      </main>
    );
  }

  if (!data) {
    return (
      <main className="page flex min-h-[70vh] items-center justify-center">
        <Spinner />
      </main>
    );
  }

  return (
    <main className="page">
      <header className="mb-5 flex items-center justify-between">
        <Logo />
        <span className="tag">split bill</span>
      </header>

      <h1 className="text-[22px] font-semibold leading-tight text-zinc-100">{data.title}</h1>
      <p className="mt-1 text-[13px] text-zinc-500">
        Hosted by {data.host.name} · {data.participants.length}{" "}
        {data.participants.length === 1 ? "person" : "people"} · {fmtRp(data.total)}
      </p>

      <section className="mt-5">
        <div className="mb-2 flex items-baseline justify-between">
          <h2 className="label">Who are you?</h2>
          <span className="text-[11px] text-zinc-600">tap your name</span>
        </div>
        <ul className="grid gap-2">
          {data.participants.map((p) => {
            const status = p.paid
              ? { text: `paid · ${fmtRp(p.total)}`, cls: "tag tag-ok" }
              : p.pending
                ? { text: "waiting for host", cls: "tag tag-warn" }
                : p.chosen
                  ? { text: fmtRp(p.total), cls: "tag tag-accent" }
                  : { text: "not picked yet", cls: "tag" };
            return (
              <li key={p.name}>
                <button
                  onClick={() => pick(p.name)}
                  disabled={!!opening}
                  className="card flex w-full items-center gap-3 px-4 py-3 text-left transition-colors hover:border-zinc-700 active:bg-zinc-900 disabled:opacity-60"
                >
                  <Avatar name={p.name} />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-sm font-medium text-zinc-100">{p.name}</span>
                    <span className={`${status.cls} mt-1`}>{status.text}</span>
                  </span>
                  {opening === p.name ? (
                    <Spinner size={16} />
                  ) : p.paid ? (
                    <Check size={16} className="text-emerald-400" />
                  ) : (
                    <span className="text-[18px] leading-none text-zinc-600">›</span>
                  )}
                </button>
              </li>
            );
          })}
        </ul>
      </section>

      <p className="mt-5 text-center text-[11px] leading-relaxed text-zinc-600">
        Not on the list, or someone already took your name? Ask {data.host.name} to add you.
      </p>

      {error && (
        <p className="mt-3 rounded-xl border border-red-900/60 bg-red-950/30 px-3.5 py-2.5 text-[13px] text-red-300">
          {error}
        </p>
      )}
    </main>
  );
}
