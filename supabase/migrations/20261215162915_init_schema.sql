-- תוכן
create table public.tracks (
  id text primary key,
  name text not null,
  description text,
  sort int not null default 0,
  target_words int not null,
  session_count int not null default 0
);
create table public.sessions (
  track text not null references public.tracks(id) on delete cascade,
  seq int not null,
  title text not null,
  words int not null,
  blocks jsonb not null,
  primary key (track, seq)
);
alter table public.tracks enable row level security;
alter table public.sessions enable row level security;
create policy "tracks readable" on public.tracks for select to anon, authenticated using (true);
create policy "sessions readable" on public.sessions for select to anon, authenticated using (true);

-- קבוצות לימוד (חברותא) והתקדמות. הגישה רק דרך פונקציות עם קוד הקבוצה.
create table public.groups (
  id uuid primary key default gen_random_uuid(),
  code text not null unique,
  name text not null,
  created_at timestamptz not null default now()
);
create table public.progress (
  group_id uuid not null references public.groups(id) on delete cascade,
  track text not null references public.tracks(id),
  next_seq int not null default 1,
  updated_at timestamptz not null default now(),
  primary key (group_id, track)
);
create table public.completions (
  id bigint generated always as identity primary key,
  group_id uuid not null references public.groups(id) on delete cascade,
  track text not null references public.tracks(id),
  seq int not null,
  completed_at timestamptz not null default now()
);
create index completions_group_idx on public.completions (group_id, completed_at desc);
alter table public.groups enable row level security;
alter table public.progress enable row level security;
alter table public.completions enable row level security;

create or replace function public._group_id(p_code text) returns uuid
language sql stable security definer set search_path = public as $$
  select id from public.groups where code = p_code
$$;
revoke all on function public._group_id(text) from public, anon, authenticated;

create or replace function public.group_state(p_code text) returns json
language plpgsql stable security definer set search_path = public as $$
declare g public.groups;
begin
  select * into g from public.groups where code = p_code;
  if g.id is null then raise exception 'group not found' using errcode = 'P0002'; end if;
  return json_build_object(
    'name', g.name,
    'created_at', g.created_at,
    'tracks', (select json_agg(json_build_object(
        'id', t.id, 'name', t.name, 'description', t.description,
        'session_count', t.session_count,
        'next_seq', coalesce(p.next_seq, 1),
        'updated_at', p.updated_at,
        'done_count', (select count(distinct c.seq) from public.completions c where c.group_id = g.id and c.track = t.id)
      ) order by t.sort)
      from public.tracks t left join public.progress p on p.group_id = g.id and p.track = t.id),
    'recent', (select coalesce(json_agg(r), '[]'::json) from (
        select c.track, c.seq, s.title, c.completed_at
        from public.completions c left join public.sessions s on s.track = c.track and s.seq = c.seq
        where c.group_id = g.id order by c.completed_at desc limit 30) r),
    'days_learned', (select count(distinct (c.completed_at at time zone 'Asia/Jerusalem')::date) from public.completions c where c.group_id = g.id)
  );
end $$;

create or replace function public.create_group(p_name text) returns json
language plpgsql security definer set search_path = public as $$
declare v_code text; v_id uuid;
begin
  if coalesce(trim(p_name), '') = '' or length(p_name) > 80 then raise exception 'bad name'; end if;
  loop
    v_code := substr(replace(gen_random_uuid()::text, '-', ''), 1, 14);
    exit when not exists (select 1 from public.groups where code = v_code);
  end loop;
  insert into public.groups(code, name) values (v_code, trim(p_name)) returning id into v_id;
  insert into public.progress(group_id, track) select v_id, id from public.tracks;
  return json_build_object('code', v_code);
end $$;

create or replace function public.complete_session(p_code text, p_track text, p_seq int) returns json
language plpgsql security definer set search_path = public as $$
declare v_id uuid := public._group_id(p_code); v_next int; v_total int;
begin
  if v_id is null then raise exception 'group not found' using errcode = 'P0002'; end if;
  select session_count into v_total from public.tracks where id = p_track;
  if v_total is null then raise exception 'bad track'; end if;
  insert into public.progress(group_id, track) values (v_id, p_track) on conflict do nothing;
  select next_seq into v_next from public.progress where group_id = v_id and track = p_track for update;
  -- רק היחידה הנוכחית מקדמת; לחיצה כפולה לא מדלגת
  if p_seq = v_next then
    insert into public.completions(group_id, track, seq) values (v_id, p_track, p_seq);
    update public.progress set next_seq = least(v_next + 1, v_total + 1), updated_at = now()
      where group_id = v_id and track = p_track;
  end if;
  return public.group_state(p_code);
end $$;

create or replace function public.set_position(p_code text, p_track text, p_seq int) returns json
language plpgsql security definer set search_path = public as $$
declare v_id uuid := public._group_id(p_code); v_total int;
begin
  if v_id is null then raise exception 'group not found' using errcode = 'P0002'; end if;
  select session_count into v_total from public.tracks where id = p_track;
  if v_total is null or p_seq < 1 or p_seq > v_total + 1 then raise exception 'bad position'; end if;
  insert into public.progress(group_id, track, next_seq) values (v_id, p_track, p_seq)
    on conflict (group_id, track) do update set next_seq = excluded.next_seq, updated_at = now();
  return public.group_state(p_code);
end $$;

create or replace function public.undo_last(p_code text, p_track text) returns json
language plpgsql security definer set search_path = public as $$
declare v_id uuid := public._group_id(p_code); v_c public.completions;
begin
  if v_id is null then raise exception 'group not found' using errcode = 'P0002'; end if;
  select * into v_c from public.completions where group_id = v_id and track = p_track order by completed_at desc, id desc limit 1;
  if v_c.id is not null then
    delete from public.completions where id = v_c.id;
    update public.progress set next_seq = v_c.seq, updated_at = now() where group_id = v_id and track = p_track;
  end if;
  return public.group_state(p_code);
end $$;

revoke all on function public.group_state(text), public.create_group(text), public.complete_session(text,text,int), public.set_position(text,text,int), public.undo_last(text,text) from public;
grant execute on function public.group_state(text), public.create_group(text), public.complete_session(text,text,int), public.set_position(text,text,int), public.undo_last(text,text) to anon, authenticated;

insert into public.tracks(id, name, description, sort, target_words) values
 ('mb', 'משנה ברורה', 'שולחן ערוך אורח חיים עם משנה ברורה, על הסדר', 1, 500),
 ('kz', 'כוזרי', 'ספר הכוזרי לרבי יהודה הלוי, על הסדר', 2, 650);
