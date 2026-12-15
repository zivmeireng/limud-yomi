-- סוד הטעינה של פונקציית admin-seed נשמר כ-sha256 בלבד. הערך האמיתי לא נשמר בריפו.
create table public.admin_config (key text primary key, value text not null);
alter table public.admin_config enable row level security;
revoke all on public.admin_config from anon, authenticated;
-- insert into public.admin_config values ('seed_secret_sha256', '<sha256 of secret>');
