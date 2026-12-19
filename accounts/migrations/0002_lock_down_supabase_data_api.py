from django.db import migrations

# Supabase auto-exposes every table in the "public" schema through its
# PostgREST-based Data API to the "anon" and "authenticated" roles. Django
# connects as the project owner role and must remain the only application
# access layer, so this migration enables row-level security (default-deny,
# no policies defined) and revokes any inherited table privileges for those
# two roles, across every table that currently exists in "public".
#
# This covers accounts_user, its M2M tables, and the built-in Django tables
# (auth_*, django_admin_log, django_session, etc.) in one pass. It is a
# one-time sweep: a future app (patients/doctors/mappings) that adds new
# tables should apply the same lock-down again for its own tables.
#
# The exception handlers make this a safe no-op on a plain/local/Docker
# PostgreSQL instance, where the "anon"/"authenticated" roles do not exist.

ENABLE_RLS_SQL = """
DO $$
DECLARE
    tbl RECORD;
BEGIN
    FOR tbl IN SELECT tablename FROM pg_tables WHERE schemaname = 'public' LOOP
        EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', tbl.tablename);
    END LOOP;
EXCEPTION WHEN OTHERS THEN
    NULL;
END $$;
"""

REVOKE_GRANTS_SQL = """
DO $$
DECLARE
    tbl RECORD;
BEGIN
    FOR tbl IN SELECT tablename FROM pg_tables WHERE schemaname = 'public' LOOP
        EXECUTE format('REVOKE ALL ON public.%I FROM anon', tbl.tablename);
        EXECUTE format('REVOKE ALL ON public.%I FROM authenticated', tbl.tablename);
    END LOOP;
EXCEPTION WHEN undefined_object THEN
    NULL;
END $$;
"""


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0001_initial"),
        ("admin", "0001_initial"),
        ("sessions", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(sql=ENABLE_RLS_SQL, reverse_sql=migrations.RunSQL.noop),
        migrations.RunSQL(sql=REVOKE_GRANTS_SQL, reverse_sql=migrations.RunSQL.noop),
    ]
