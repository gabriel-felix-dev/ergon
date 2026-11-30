-- Execute após script-ergon.sql no SQL Editor do Supabase.
-- A aplicação usa PostgreSQL via backend, sem Supabase Auth ou Data API.
ALTER TABLE public."Administrador" ENABLE ROW LEVEL SECURITY;
ALTER TABLE public."PlanoAssinatura" ENABLE ROW LEVEL SECURITY;
ALTER TABLE public."AssistenciaTecnica" ENABLE ROW LEVEL SECURITY;
ALTER TABLE public."GerenteAssistencia" ENABLE ROW LEVEL SECURITY;
ALTER TABLE public."ConviteCadastro" ENABLE ROW LEVEL SECURITY;
ALTER TABLE public."RecuperacaoSenha" ENABLE ROW LEVEL SECURITY;
ALTER TABLE public."CobrancaAssinatura" ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON ALL TABLES IN SCHEMA public FROM anon, authenticated, service_role;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM anon, authenticated, service_role;
