-- Aplicar antes da API que oferece exclusão lógica de cobranças.
-- Preserva valores, pagamentos, vínculos e a unicidade por assistência/período.
-- Uma cobrança excluída não é recriada pela emissão manual ou automática.
BEGIN;
ALTER TABLE public."CobrancaAssinatura"
    ADD COLUMN IF NOT EXISTS "Ativo" BOOLEAN NOT NULL DEFAULT TRUE;
COMMIT;
