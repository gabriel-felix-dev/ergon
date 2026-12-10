-- Guarda somente assistência/competência das cobranças removidas fisicamente,
-- impedindo que a emissão recrie os itens selecionados. Não exclui dados.
BEGIN;
CREATE TABLE IF NOT EXISTS public."CobrancaAssistenciaExcluida" (
    "IdAssistenciaTecnica" INTEGER NOT NULL REFERENCES public."AssistenciaTecnica" ("Id"),
    "Ano" SMALLINT NOT NULL CHECK ("Ano" BETWEEN 2000 AND 9999),
    "Mes" SMALLINT NOT NULL CHECK ("Mes" BETWEEN 1 AND 12),
    "ExcluidoEm" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY ("IdAssistenciaTecnica", "Ano", "Mes")
);
ALTER TABLE public."CobrancaAssistenciaExcluida" ENABLE ROW LEVEL SECURITY;
DO $$ DECLARE r TEXT; BEGIN
    FOREACH r IN ARRAY ARRAY['anon','authenticated','service_role'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN
            EXECUTE format('REVOKE ALL ON public."CobrancaAssistenciaExcluida" FROM %I', r);
        END IF;
    END LOOP;
END $$;
COMMIT;
