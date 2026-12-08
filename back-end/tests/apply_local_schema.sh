#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
export PGPASSWORD=ergon_test_local
for db in ergon_admin_test ergon_tenant_test; do
    # Nomes fixos, host local e usuário de testes: nunca use este script no Supabase.
    psql -h 127.0.0.1 -U ergon_test -d "$db" -v ON_ERROR_STOP=1 -c 'DROP SCHEMA public CASCADE; CREATE SCHEMA public;'
    psql -h 127.0.0.1 -U ergon_test -d "$db" -v ON_ERROR_STOP=1 -f data-base/script/script-ergon.sql
    psql -h 127.0.0.1 -U ergon_test -d "$db" -v ON_ERROR_STOP=1 -f data-base/script/migracao-001-multi-tenant.sql
    psql -h 127.0.0.1 -U ergon_test -d "$db" -v ON_ERROR_STOP=1 -f data-base/script/migracao-002-os-pecas-conclusao.sql
    psql -h 127.0.0.1 -U ergon_test -d "$db" -v ON_ERROR_STOP=1 -f data-base/script/migracao-003-preco-unitario-os.sql
    psql -h 127.0.0.1 -U ergon_test -d "$db" -v ON_ERROR_STOP=1 -f data-base/script/migracao-004-preco-cadastro-peca.sql
done
