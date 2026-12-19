from django.db import migrations

# Dedicated lock-down for the new patients_patient table. Deliberately does
# NOT rely on the accounts app's lock-down migration (which only swept the
# tables that existed in "public" at the time it ran) — any new table needs
# its own grant to this protection.
#
# Enables row-level security (default-deny, no policies) and revokes any
# inherited privileges for Supabase's "anon"/"authenticated" Data API roles,
# so Django remains the only access path to patient data.
#
# The exception handlers make this a safe no-op on a plain/local/Docker
# PostgreSQL instance, where those roles do not exist.

LOCK_DOWN_SQL = """
DO $$
BEGIN
    EXECUTE 'ALTER TABLE patients_patient ENABLE ROW LEVEL SECURITY';
EXCEPTION WHEN OTHERS THEN
    NULL;
END $$;

DO $$
BEGIN
    EXECUTE 'REVOKE ALL ON patients_patient FROM anon';
EXCEPTION WHEN undefined_object THEN
    NULL;
END $$;

DO $$
BEGIN
    EXECUTE 'REVOKE ALL ON patients_patient FROM authenticated';
EXCEPTION WHEN undefined_object THEN
    NULL;
END $$;
"""


class Migration(migrations.Migration):

    dependencies = [
        ("patients", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(sql=LOCK_DOWN_SQL, reverse_sql=migrations.RunSQL.noop),
    ]
