-- Execute uma vez após a migração 003, com backup do banco existente.
BEGIN;
ALTER TABLE public."Peca" ADD COLUMN "ValorUnitario" NUMERIC(12,2)
    CHECK ("ValorUnitario" >= 0);
-- Aproveite somente preços históricos sem divergência. Nos demais casos, o
-- cadastro deve receber um preço explícito antes de ser usado em novas OSs.
UPDATE public."Peca" p SET "ValorUnitario"=historico.preco
FROM (
    SELECT "IdAssistenciaTecnica", "IdPeca", MIN("ValorUnitario") AS preco
    FROM public."OrdemServicoPeca" WHERE "ValorUnitario" IS NOT NULL
    GROUP BY "IdAssistenciaTecnica", "IdPeca"
    HAVING COUNT(DISTINCT "ValorUnitario")=1
) historico
WHERE p."IdAssistenciaTecnica"=historico."IdAssistenciaTecnica" AND p."Id"=historico."IdPeca";
-- Os preços já registrados em OrdemServicoPeca são preservados como o preço
-- contratado na OS, independentemente de futuras mudanças no cadastro.
COMMIT;
