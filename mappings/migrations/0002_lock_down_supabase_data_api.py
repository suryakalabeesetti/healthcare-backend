from django.db import migrations

# Dedicated lock-down for mappings_patientdoctormapping, following the same
# intent as the accounts/patients/doctors lock-down migrations, but with a
# stricter failure mode:
#
# - ENABLE ROW LEVEL SECURITY runs unconditionally, with no exception
#   handling. On a table we just created and own, this should never fail;
#   if it ever does, that is unexpected and the migration MUST fail rather
#   than silently continue with RLS left off.
# - REVOKE ... FROM PUBLIC always runs — PUBLIC is a real pseudo-role on
#   every PostgreSQL install, not a Supabase-specific one, so this needs no
#   existence check.
# - REVOKE ... FROM anon / authenticated only runs after explicitly
#   checking the role exists (via pg_roles), rather than attempting the
#   REVOKE and swallowing a broad "EXCEPTION WHEN OTHERS". That keeps this
#   migration portable to plain PostgreSQL (where those roles are simply
#   absent, so the IF EXISTS guard skips them) without masking a real,
#   unexpected error from a bad REVOKE statement.

ENABLE_RLS_SQL = """
ALTER TABLE mappings_patientdoctormapping ENABLE ROW LEVEL SECURITY;
"""

REVOKE_PUBLIC_SQL = """
REVOKE ALL ON mappings_patientdoctormapping FROM PUBLIC;
"""

REVOKE_SUPABASE_ROLES_SQL = """
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
        EXECUTE 'REVOKE ALL ON mappings_patientdoctormapping FROM anon';
    END IF;

    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
        EXECUTE 'REVOKE ALL ON mappings_patientdoctormapping FROM authenticated';
    END IF;
END $$;
"""


class Migration(migrations.Migration):

    dependencies = [
        ("mappings", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(sql=ENABLE_RLS_SQL, reverse_sql=migrations.RunSQL.noop),
        migrations.RunSQL(sql=REVOKE_PUBLIC_SQL, reverse_sql=migrations.RunSQL.noop),
        migrations.RunSQL(sql=REVOKE_SUPABASE_ROLES_SQL, reverse_sql=migrations.RunSQL.noop),
    ]
