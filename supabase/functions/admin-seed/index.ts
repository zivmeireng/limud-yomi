// Admin tool: upserts study sessions (content) for a track. Protected by a secret whose sha256 is in admin_config.
import { createClient } from "npm:@supabase/supabase-js@2.45.4";

const sb = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!);

async function sha256(s: string) {
  const h = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s));
  return [...new Uint8Array(h)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

Deno.serve(async (req) => {
  if (req.method !== "POST") return new Response("method", { status: 405 });
  const secret = req.headers.get("x-seed-secret") ?? "";
  const { data: cfg } = await sb.from("admin_config").select("value").eq("key", "seed_secret_sha256").single();
  if (!cfg || !secret || (await sha256(secret)) !== cfg.value) return new Response("denied", { status: 403 });
  const body = await req.json();
  if (body.action === "upsert") {
    const { error } = await sb.from("sessions").upsert(body.rows, { onConflict: "track,seq" });
    if (error) return Response.json({ error: error.message }, { status: 500 });
    return Response.json({ ok: true, n: body.rows.length });
  }
  if (body.action === "finalize") {
    // remove sessions beyond the new count and store the count
    const { error: e1 } = await sb.from("sessions").delete().eq("track", body.track).gt("seq", body.count);
    const { error: e2 } = await sb.from("tracks").update({ session_count: body.count }).eq("id", body.track);
    if (e1 || e2) return Response.json({ error: (e1 ?? e2)!.message }, { status: 500 });
    return Response.json({ ok: true });
  }
  return new Response("bad action", { status: 400 });
});
