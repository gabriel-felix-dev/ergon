-- Execute uma vez após a migração 001, com backup do banco existente.
BEGIN;
ALTER TABLE public."OrdemServico" ADD COLUMN "DataConclusao" DATE;
-- A data das conclusões antigas é desconhecida; não invente uma data histórica.
UPDATE public."OrdemServico" SET "Status"='Concluída' WHERE "Status"='Aguardando pagamento';
ALTER TABLE public."OrdemServico" DROP CONSTRAINT "OrdemServico_Status_check";
ALTER TABLE public."OrdemServico" ADD CONSTRAINT "OrdemServico_Status_check"
    CHECK ("Status" IN ('Em aberto','Em andamento','Aguardando peças','Concluída','Cancelada','Paga'));
CREATE TABLE public."OrdemServicoPeca" (
    "IdAssistenciaTecnica" INTEGER NOT NULL,
    "IdOrdemServico" INTEGER NOT NULL,
    "IdPeca" INTEGER NOT NULL,
    "Quantidade" INTEGER NOT NULL CHECK ("Quantidade" > 0),
    PRIMARY KEY ("IdAssistenciaTecnica", "IdOrdemServico", "IdPeca"),
    FOREIGN KEY ("IdAssistenciaTecnica", "IdOrdemServico") REFERENCES public."OrdemServico" ("IdAssistenciaTecnica", "Id"),
    FOREIGN KEY ("IdAssistenciaTecnica", "IdPeca") REFERENCES public."Peca" ("IdAssistenciaTecnica", "Id")
);
-- O estoque já foi reservado pelo sistema anterior: copie o vínculo sem nova baixa.
INSERT INTO public."OrdemServicoPeca" ("IdAssistenciaTecnica","IdOrdemServico","IdPeca","Quantidade")
    SELECT "IdAssistenciaTecnica","Id","IdPeca",1 FROM public."OrdemServico" WHERE "IdPeca" IS NOT NULL;
ALTER TABLE public."OrdemServicoPeca" ENABLE ROW LEVEL SECURITY;
DO $$ DECLARE r TEXT; BEGIN
    FOREACH r IN ARRAY ARRAY['anon','authenticated','service_role'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN
            EXECUTE format('REVOKE ALL ON public."OrdemServicoPeca" FROM %I', r);
        END IF;
    END LOOP;
END $$;
COMMIT;
