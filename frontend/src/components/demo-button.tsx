"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { api, clearCache, messageOf } from "@/lib/api";
import { Button } from "./ui";

export function DemoButton({ variant = "mark", children = "Try the demo" }: { variant?: "mark" | "outline"; children?: React.ReactNode }) {
  const router = useRouter();
  const [state, setState] = useState<{ busy: boolean; error?: string }>({ busy: false });
  const start = async () => {
    setState({ busy: true });
    try { await api("POST", "/auth/demo"); await clearCache(); router.push("/dashboard"); }
    catch (e) { setState({ busy: false, error: messageOf(e) }); }
  };
  return (
    <span className="inline-flex flex-col gap-1.5">
      <Button variant={variant} busy={state.busy} onClick={start}>{state.busy ? "Preparing your demo" : children}</Button>
      {state.error && <span role="alert" className="max-w-xs whitespace-normal text-sm text-conflict">{state.error}</span>}
    </span>
  );
}
