-- Somente desenvolvimento: executado no PostgreSQL local do WSL.
CREATE ROLE ergon_test LOGIN PASSWORD 'ergon_test_local';
CREATE DATABASE ergon_admin_test OWNER ergon_test;
CREATE DATABASE ergon_tenant_test OWNER ergon_test;
