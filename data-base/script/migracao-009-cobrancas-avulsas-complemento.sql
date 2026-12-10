-- Acrescenta informações de cobrança sem alterar valores ou pagamentos.
-- A unicidade mensal é mantida apenas para mensalidades; avulsas são explícitas.
BEGIN;
ALTER TABLE public."CobrancaAssinatura"
    ADD COLUMN IF NOT EXISTS "Tipo" TEXT NOT NULL DEFAULT 'Mensalidade',
    ADD COLUMN IF NOT EXISTS "Complemento" TEXT NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS "DataVencimento" DATE;
DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conrelid='public."CobrancaAssinatura"'::regclass AND conname='CK_Cobranca_TipoVencimento') THEN
        ALTER TABLE public."CobrancaAssinatura" ADD CONSTRAINT "CK_Cobranca_TipoVencimento"
            CHECK (("Tipo"='Mensalidade' AND "DataVencimento" IS NULL)
                OR ("Tipo"='Avulsa' AND "DataVencimento" IS NOT NULL));
    END IF;
    IF EXISTS (SELECT 1 FROM pg_constraint WHERE conrelid='public."CobrancaAssinatura"'::regclass AND conname='UX_Cobranca_Periodo') THEN
        ALTER TABLE public."CobrancaAssinatura" DROP CONSTRAINT "UX_Cobranca_Periodo";
    END IF;
END $$;
CREATE UNIQUE INDEX IF NOT EXISTS "UX_Cobranca_MensalidadePeriodo"
    ON public."CobrancaAssinatura" ("IdAssistenciaTecnica","Mes","Ano") WHERE "Tipo"='Mensalidade';
-- A primeira aplicação fornece a referência às mensalidades existentes.
-- Reaplicar não sobrescreve um complemento editado ou removido posteriormente.
DO $$ BEGIN
    IF to_regclass('public."CobrancaAvulsaCriacao"') IS NULL THEN
        UPDATE public."CobrancaAssinatura" SET "Complemento"='Mensalidade - ' ||
            (ARRAY['janeiro','fevereiro','março','abril','maio','junho','julho','agosto','setembro','outubro','novembro','dezembro'])[("Mes" % 12)+1]
            || '/' || ("Ano" + CASE WHEN "Mes"=12 THEN 1 ELSE 0 END)::text
            WHERE "Tipo"='Mensalidade' AND "Complemento"='';
    END IF;
END $$;
-- Conserva somente o controle de requisição após uma exclusão física,
-- impedindo que uma repetição da requisição recrie uma avulsa removida.
CREATE TABLE IF NOT EXISTS public."CobrancaAvulsaCriacao" (
    "Chave" UUID PRIMARY KEY,
    "IdAssistenciaTecnica" INTEGER NOT NULL REFERENCES public."AssistenciaTecnica" ("Id"),
    "IdCobranca" INTEGER UNIQUE REFERENCES public."CobrancaAssinatura" ("Id") ON DELETE SET NULL,
    "DigestPayload" CHAR(64) NOT NULL,
    "CriadoEm" TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
ALTER TABLE public."CobrancaAvulsaCriacao" ENABLE ROW LEVEL SECURITY;
DO $$ DECLARE r TEXT; BEGIN
    FOREACH r IN ARRAY ARRAY['anon','authenticated','service_role'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname=r) THEN
            EXECUTE format('REVOKE ALL ON public."CobrancaAvulsaCriacao" FROM %I',r);
        END IF;
    END LOOP;
END $$;
COMMIT;
