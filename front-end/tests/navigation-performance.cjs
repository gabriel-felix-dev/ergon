// Somente servidor de testes local com banco descartável (README.md).
const { chromium, expect } = require(process.env.PLAYWRIGHT_MODULE || 'playwright/test')
const base = process.env.ERGON_TEST_URL || 'http://127.0.0.1:5176'
if (!['localhost','127.0.0.1'].includes(new URL(base).hostname)) throw Error('Use somente o frontend LOCAL de testes')

;(async () => {
  const browser = await chromium.launch({ headless:true })
  const page = await browser.newPage({ viewport:{width:1440,height:1000} })
  const errors = []
  page.on('pageerror', e => errors.push(e.message))
  try {
    const technical = await page.request.post(base+'/api/auth/login', { data:{area:'assistencia',email:'tecnico1@test.local',senha:'Teste1!a'} })
    expect(technical.status()).toBe(200)
    const {token} = await technical.json()
    for (let n=1; n<=55; n++) {
      const response = await page.request.post(base+'/api/operacao/solicitacoes', {
        headers:{Authorization:'Bearer '+token}, data:{Assunto:`Navegação ${String(n).padStart(3,'0')}`,Descricao:'Teste de paginação'},
      })
      expect(response.status()).toBe(201)
    }
    const login = async email => {
      await page.goto(base)
      await page.getByLabel('Tipo de acesso').selectOption('assistencia')
      await page.getByLabel('Email',{exact:true}).fill(email)
      await page.getByLabel('Senha',{exact:true}).fill('Teste1!a')
      await page.getByRole('button',{name:'Entrar no sistema'}).click()
      await expect(page.locator('.home-panels')).toBeVisible()
    }
    await login('gerente1@test.local')
    const reads = []
    page.on('request', request => { if(request.method()==='GET' && request.url().includes('/api/operacao/')) reads.push(new URL(request.url())) })
    const nav = page.getByRole('navigation',{name:'Navegação da assistência'})
    await nav.getByRole('button',{name:'Solicitações',exact:true}).click()
    await expect(page.locator('tbody tr')).toHaveCount(50)
    await expect(page.getByText('Página 1 de 2',{exact:true})).toBeVisible()
    await page.getByRole('button',{name:'Próxima',exact:true}).click()
    await expect(page.getByText('Página 2 de 2',{exact:true})).toBeVisible()
    await expect(page.locator('tbody tr')).toHaveCount(7)
    await page.getByLabel('Pesquisar registros').fill('Navegação 055')
    await expect(page.locator('tbody tr')).toHaveCount(1)
    await expect(page.getByRole('cell',{name:'Navegação 055',exact:true})).toBeVisible()
    await expect(page.getByText('Página 1 de 1',{exact:true})).toBeVisible()
    await page.getByLabel('Pesquisar registros').fill('')
    await expect(page.locator('tbody tr')).toHaveCount(50)
    await page.waitForLoadState('networkidle')
    const optionsReads = reads.filter(url => url.pathname.endsWith('/opcoes')).length
    await nav.getByRole('button',{name:'Peças',exact:true}).click()
    await expect(page.getByRole('heading',{name:'Peças',exact:true})).toBeVisible()
    await expect(page.getByText('Carregando…',{exact:true})).toHaveCount(0)
    const requestReads = () => reads.filter(url => url.pathname.endsWith('/solicitacoes')).length
    const beforeReturn = requestReads()
    await nav.getByRole('button',{name:'Solicitações',exact:true}).click()
    await expect(page.locator('tbody tr')).toHaveCount(50)
    await page.waitForLoadState('networkidle')
    expect(requestReads()).toBe(beforeReturn)
    expect(reads.filter(url => url.pathname.endsWith('/opcoes')).length).toBe(optionsReads)
    await nav.getByRole('button',{name:'Solicitações',exact:true}).click()
    await expect(page.locator('tbody tr')).toHaveCount(50)
    await page.getByRole('button',{name:'Nova solicitação',exact:true}).click()
    let dialog = page.getByRole('dialog')
    await dialog.getByLabel('Assunto',{exact:true}).fill('Criada após cache')
    await dialog.getByLabel('Descrição',{exact:true}).fill('A lista deve atualizar após salvar')
    await dialog.getByRole('button',{name:'Cadastrar',exact:true}).click()
    await expect(dialog).not.toBeVisible()
    await expect(page.getByRole('cell',{name:'Criada após cache',exact:true})).toBeVisible()
    await page.getByLabel('Abrir menu do usuário').click()
    await page.getByRole('button',{name:'Alterar dados',exact:true}).click()
    await expect(page.getByLabel('Nome',{exact:true})).toHaveValue('gerente1')
    await page.getByLabel('Nome',{exact:true}).fill('Edição ainda não salva')
    await page.evaluate(() => window.dispatchEvent(new Event('focus')))
    await expect(page.getByLabel('Nome',{exact:true})).toHaveValue('Edição ainda não salva')
    await page.getByLabel('Abrir menu do usuário').click()
    await page.getByRole('button',{name:'Sair',exact:true}).click()
    await expect(page.getByRole('heading',{name:'Acesse sua conta',exact:true})).toBeVisible()
    await login('gerente2@test.local')
    await nav.getByRole('button',{name:'Solicitações',exact:true}).click()
    await expect(page.getByText('Nenhum registro encontrado',{exact:true})).toBeVisible()
    await expect(page.getByRole('cell',{name:'Criada após cache',exact:true})).toHaveCount(0)
    if(errors.length) throw Error(errors.join('\n'))
    console.log('OK: paginação real, busca global, navegação em cache, opções sem repetição, invalidação após cadastro, formulário preservado e cache isolado por sessão.')
  } finally { await browser.close() }
})().catch(e => { console.error(e); process.exitCode=1 })
