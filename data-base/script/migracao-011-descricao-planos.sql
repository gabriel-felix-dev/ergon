-- Acrescenta informações comerciais sem alterar preços, categorias ou permissões.
BEGIN;
DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns
        WHERE table_schema='public' AND table_name='PlanoAssinatura' AND column_name='Descricao') THEN
        ALTER TABLE public."PlanoAssinatura" ADD COLUMN "Descricao" TEXT NOT NULL DEFAULT '';
        UPDATE public."PlanoAssinatura" SET "Descricao" = CASE "Categoria"
            WHEN 'Premium' THEN E'Funcionários sem limite de cadastro.\nCadastro de fornecedores, receitas e despesas.\nDashboard e relatórios analíticos.\nAcesso ao assistente de IA.'
            ELSE E'Até 1 gerente e 5 técnicos ativos.\nSem cadastro de fornecedores, receitas e despesas.\nSem acesso a relatórios analíticos.\nSem acesso ao assistente de IA.' END;
    END IF;
END $$;
COMMIT;
