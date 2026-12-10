-- Libera períodos excluídos pela regra anterior, preservando cobranças e pagamentos.
-- Exclusões selecionadas de outros períodos mantêm seu comportamento.
-- As tabelas legadas permanecem compatíveis; não existe bloqueio global na API nova.
BEGIN;
SELECT pg_advisory_xact_lock(79132002);
DELETE FROM public."CobrancaAssistenciaExcluida" e
USING public."PeriodoCobrancaExcluido" p
WHERE e."Mes"=p."Mes" AND e."Ano"=p."Ano";
DELETE FROM public."PeriodoCobrancaExcluido";
COMMIT;
