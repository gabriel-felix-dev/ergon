-- Execute uma vez após a migração 002, com backup do banco existente.
BEGIN;
ALTER TABLE public."OrdemServicoPeca" ADD COLUMN "ValorUnitario" NUMERIC(12,2)
    CHECK ("ValorUnitario" >= 0);
-- NULL identifica preços históricos desconhecidos. Não distribua o total antigo
-- entre peças nem altere valores de OS, pagamentos, receitas ou estoques.
COMMIT;
