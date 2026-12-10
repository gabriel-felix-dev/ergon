-- Exclusão física em lote: guarda apenas a competência cancelada para impedir
-- que cron, emissão manual ou edição recriem cobranças daquele período.
-- Não altera nem exclui cobranças existentes. Pode ser reaplicada.
BEGIN;
CREATE TABLE IF NOT EXISTS public."PeriodoCobrancaExcluido" (
    "Ano" SMALLINT NOT NULL CHECK ("Ano" BETWEEN 2000 AND 9999),
    "Mes" SMALLINT NOT NULL CHECK ("Mes" BETWEEN 1 AND 12),
    "ExcluidoEm" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY ("Ano", "Mes")
);
ALTER TABLE public."PeriodoCobrancaExcluido" ENABLE ROW LEVEL SECURITY;
DO $$ DECLARE r TEXT; BEGIN
    FOREACH r IN ARRAY ARRAY['anon','authenticated','service_role'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN
            EXECUTE format('REVOKE ALL ON public."PeriodoCobrancaExcluido" FROM %I', r);
        END IF;
    END LOOP;
END $$;
COMMIT;
