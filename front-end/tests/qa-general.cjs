// Browser integration against a LOCAL preview; every API and CEP response is mocked.
// PLAYWRIGHT_MODULE may point to an existing playwright/test installation.
const { chromium, expect } = require(process.env.PLAYWRIGHT_MODULE || 'playwright/test')
const path = require('node:path')
const fs = require('node:fs')
const base = process.env.ERGON_TEST_URL || 'http://127.0.0.1:5188'
if (!['127.0.0.1','localhost'].includes(new URL(base).hostname)) throw Error('Use somente um preview LOCAL')
const output = path.resolve(__dirname, '../../temp/tenant-verification')
const business = {Id:1,Nome:'Assistência QA',Documento:'12345678000100',Email:'qa@example.test',Telefone:'11999999999',Ativo:true,Endereco:'Rua antiga, 42',Logradouro:'Rua antiga',Numero:'42',Complemento:'Sala 2',Bairro:'Centro',Cep:'59000000',Cidade:'Natal',Estado:'RN',IdPlanoAssinatura:1,Plano:'Premium',ValorMensal:99,Cobrancas:[]}
const address = {logradouro:'Praça da Sé',bairro:'Sé',localidade:'São Paulo',uf:'SP'}
const longName = 'Gabriel de Teste com Sobrenome Muito Longo para Conferência do Menu'

;(async () => {
  fs.mkdirSync(output, {recursive:true})
  const browser = await chromium.launch({headless:true, ...(process.env.CHROME_PATH ? {executablePath:process.env.CHROME_PATH} : {})})
  const errors = [], writes = [], cepCalls = [], unexpected = []
  const context = await browser.newContext({viewport:{width:1440,height:1000},locale:'pt-BR'})
  let legacy = false, mode = 'success', releaseLookup
  await context.route('**/*', async route => {
    const req = route.request(), url = new URL(req.url())
    if (url.origin === 'https://viacep.com.br') {
      cepCalls.push(url.pathname)
      const selectedMode = mode
      if (['delayed','timeout'].includes(selectedMode)) await new Promise(resolve => { releaseLookup = resolve })
      if (selectedMode === 'offline') return route.abort('failed')
      if (selectedMode === 'server-error') return route.fulfill({status:503,body:'Unavailable'})
      if (selectedMode === 'generic') return route.fulfill({json:{logradouro:'',bairro:'',localidade:'São Paulo',uf:'SP'}})
      return route.fulfill({json:selectedMode === 'missing' ? {erro:true} : address})
    }
    if (url.origin !== new URL(base).origin) { unexpected.push(req.url()); return route.abort() }
    if (!url.pathname.startsWith('/api/')) return route.continue()
    const resource = url.pathname.slice(4)
    if (req.method() !== 'GET') { writes.push({resource,data:req.postDataJSON()}); return route.fulfill({json:{ok:true}}) }
    let data = {}
    if (resource === '/convites/qa-local') data = {Tipo:'Assistencia',Email:'qa@example.test'}
    else if (resource.startsWith('/planos')) data = [{Id:1,Nome:'Premium',ValorMensal:99,Ativo:true}]
    else if (resource === '/assistencias') data = [business]
    else if (resource === '/assistencias/1' || resource === '/operacao/assistencia') data = legacy ? {...business,Logradouro:null,Cep:null} : business
    else if (resource === '/operacao/resumo') data = {osAbertas:0,dispositivos:0,porResponsavel:[],solicitacoes:[],porStatus:[]}
    else if (resource.startsWith('/operacao/') && !['/operacao/opcoes','/operacao/resumo'].includes(resource)) data = {itens:[],total:0}
    return route.fulfill({json:data})
  })
  const page = await context.newPage()
  page.on('pageerror', error => errors.push(error.message))
  const auth = async role => {
    const admin = role.startsWith('Administrador')
    const usuario = {nome:longName,email:'qa@example.test',kind:admin ? 'admin':'tenant',tipo:admin ? role.split(' ')[1]:role,master:role === 'Administrador Master',assistencia:'Assistência QA',categoria:'Premium'}
    await page.addInitScript(session => sessionStorage.setItem('ergon-admin',JSON.stringify(session)), {token:'qa-local-fake',usuario})
    await page.goto(base)
    await expect(page.locator('.user-menu summary')).toBeVisible()
  }
  const openMenu = async () => page.getByLabel('Abrir menu do usuário').click()
  const assertCepFirst = async root => {
    const names = await root.locator('input').evaluateAll(nodes => nodes.map(n => n.name.toLowerCase()).filter(n => ['cep','logradouro','numero','complemento','bairro','cidade','estado'].includes(n)))
    expect(names).toEqual(['cep','logradouro','numero','complemento','bairro','cidade','estado'])
  }
  const lookup = async (root, cep = '01001-000') => {
    await root.getByLabel('CEP',{exact:true}).fill(cep)
    await expect(root.getByLabel('Cidade',{exact:true})).toHaveValue('São Paulo')
    await expect(root.getByLabel('Estado',{exact:true})).toHaveValue('SP')
    await expect(root.getByLabel('Logradouro',{exact:true})).toHaveValue('Praça da Sé')
  }
  try {
    for (const role of ['Administrador Master','Administrador Comum','Gerente','Tecnico','Cliente']) {
      await auth(role)
      expect(await page.locator('.user-menu summary').innerText()).not.toContain('⌄')
      expect(await page.locator('.user-menu strong').getAttribute('title')).toBe(longName)
      await page.getByLabel('Abrir menu do usuário').focus()
      await page.keyboard.press('Space')
      await expect(page.locator('.user-menu details')).toHaveAttribute('open','')
      await page.keyboard.press('Escape')
      await expect(page.locator('.user-menu details')).not.toHaveAttribute('open','')
      await openMenu()
      expect(await page.getByRole('button',{name:'Minha assistência',exact:true}).count()).toBe(role === 'Gerente' ? 1:0)
      expect(await page.getByRole('button',{name:'Usuários',exact:true}).count()).toBe(['Gerente','Administrador Master'].includes(role) ? 1:0)
      for (const width of [1440,375]) {
        await page.setViewportSize({width,height:1000})
        const menu = await page.locator('.user-menu .dropdown').boundingBox()
        expect(menu.x).toBeGreaterThanOrEqual(0)
        expect(menu.x + menu.width).toBeLessThanOrEqual(width)
        await page.screenshot({path:path.join(output,`general-menu-${role.replaceAll(' ','-')}-${width}.png`)})
      }
      await page.setViewportSize({width:1440,height:1000})
      await page.locator('h1').click()
      await expect(page.locator('.user-menu details')).not.toHaveAttribute('open','')
    }

    await auth('Gerente'); await openMenu(); await page.getByRole('button',{name:'Minha assistência',exact:true}).click()
    const main = page.locator('main')
    await expect(main).toHaveAttribute('aria-busy','false')
    await assertCepFirst(main)
    const before = cepCalls.length
    await expect(main.getByLabel('Logradouro',{exact:true})).toHaveValue('Rua antiga')
    expect(cepCalls.length).toBe(before)
    await main.getByLabel('CEP',{exact:true}).fill('123')
    await expect(main.locator('.address-hint')).toContainText('8 dígitos')
    expect(cepCalls.length).toBe(before)
    await lookup(main)
    await expect(main.getByLabel('Número',{exact:true})).toHaveValue('42')
    await expect(main.getByLabel('Complemento',{exact:true})).toHaveValue('Sala 2')
    mode = 'missing'
    await main.getByLabel('CEP',{exact:true}).fill('99999999')
    await expect(main.locator('.address-hint')).toContainText('CEP não encontrado')
    await expect(main.getByLabel('Logradouro',{exact:true})).toHaveValue('Praça da Sé')
    mode = 'generic'
    await main.getByLabel('CEP',{exact:true}).fill('77777777')
    await expect(main.getByLabel('Logradouro',{exact:true})).toHaveValue('')
    await expect(main.getByLabel('Bairro',{exact:true})).toHaveValue('')
    await expect(main.getByLabel('Número',{exact:true})).toHaveValue('42')
    for (mode of ['offline','server-error']) {
      await main.getByLabel('CEP',{exact:true}).fill(mode === 'offline' ? '11111111':'22222222')
      await expect.poll(() => cepCalls.at(-1)).toBe(`/ws/${mode === 'offline' ? '11111111':'22222222'}/json/`)
      await expect(main.locator('.address-hint')).toContainText('indisponível')
      await main.getByLabel('Logradouro',{exact:true}).fill('Rua manual')
    }
    mode = 'timeout'
    await main.getByLabel('CEP',{exact:true}).fill('66666666')
    await expect(main.locator('.address-hint')).toContainText('Buscando')
    await expect(main.locator('.address-hint')).toContainText('indisponível', {timeout:8000})
    releaseLookup()
    releaseLookup = null
    mode = 'delayed'
    await main.getByLabel('CEP',{exact:true}).fill('33333333')
    await expect(main.locator('.address-hint')).toContainText('Buscando')
    await expect.poll(() => Boolean(releaseLookup)).toBe(true)
    await main.getByLabel('Logradouro',{exact:true}).fill('Manual durante consulta')
    releaseLookup()
    await expect(main.locator('.address-hint')).toContainText('Consulta concluída')
    await expect(main.getByLabel('Logradouro',{exact:true})).toHaveValue('Manual durante consulta')
    releaseLookup = null
    await main.getByLabel('CEP',{exact:true}).fill('44444444')
    await expect.poll(() => Boolean(releaseLookup)).toBe(true)
    mode = 'success'
    await main.getByLabel('CEP',{exact:true}).fill('55555555')
    await expect(main.locator('.address-hint')).toContainText('Consulta concluída')
    await main.getByLabel('Logradouro',{exact:true}).fill('Preservar contra resposta antiga')
    releaseLookup()
    await main.getByRole('button',{name:'Salvar alterações'}).click()
    await expect.poll(() => writes.filter(w => w.resource === '/operacao/assistencia').length).toBe(1)
    expect(writes.at(-1).data.Logradouro).toBe('Preservar contra resposta antiga')
    expect(writes.at(-1).data.Cep).toBe('55555555')

    for (legacy of [false,true]) {
      await auth('Administrador Comum')
      await page.getByRole('navigation').getByRole('button',{name:'Assistências',exact:true}).click()
      await page.getByRole('button',{name:business.Nome,exact:true}).click()
      await page.getByRole('button',{name:'Editar dados'}).click()
      const dialog = page.getByRole('dialog')
      if (legacy) {
        await expect(dialog.getByLabel('Endereço cadastrado')).toHaveValue(business.Endereco)
        await dialog.getByRole('button',{name:'Preencher endereço por CEP'}).click()
        await dialog.getByLabel('Número',{exact:true}).fill('42')
      }
      await assertCepFirst(dialog)
      await lookup(dialog)
      await dialog.getByRole('button',{name:'Salvar',exact:true}).click()
      await expect.poll(() => writes.filter(w => w.resource === '/assistencias/1').length).toBe(legacy ? 2:1)
      expect(writes.at(-1).data.enderecoEstruturado).toBe(true)
      expect(writes.at(-1).data.cidade).toBe('São Paulo')
    }

    // A separate page has no authenticated init script.
    const invitePage = await context.newPage()
    invitePage.on('pageerror', error => errors.push(error.message))
    await invitePage.goto(base + '/?convite=qa-local')
    await expect(invitePage.getByRole('heading',{name:'Dados da assistência'})).toBeVisible()
    await assertCepFirst(invitePage)
    await lookup(invitePage)
    for (const [label,value] of Object.entries({'Nome completo':'Pessoa QA','CPF do gerente':'12345678909','Celular':'11999999999','Email':'qa@example.test','Confirme o email':'qa@example.test','Senha':'Teste1!a','Confirme a senha':'Teste1!a','Nome da assistência':'Assistência QA','CNPJ da assistência':'12345678000100','Email comercial':'empresa@example.test','Confirme o email comercial':'empresa@example.test','Telefone':'11999999999','Número':'42'})) {
      await invitePage.getByLabel(label,{exact:true}).fill(value)
    }
    await invitePage.getByLabel('Plano de assinatura').selectOption('1')
    await invitePage.screenshot({path:path.join(output,'general-invite-address.png'),fullPage:true})
    await invitePage.getByRole('button',{name:'Cadastrar',exact:true}).click()
    await expect.poll(() => writes.filter(w => w.resource === '/convites/qa-local/aceitar').length).toBe(1)
    expect(writes.at(-1).data.assistencia.cidade).toBe('São Paulo')
    expect(writes.at(-1).data.assistencia.numero).toBe('42')
    expect(errors).toEqual([])
    expect(unexpected).toEqual([])
    console.log('QA geral: 5 perfis; menus desktop/mobile e teclado; 3 formulários; legado; CEP válido/inválido/inexistente/offline/503/timeout; edição manual e respostas concorrentes; payloads preservados. Sem backend ou banco.')
  } finally { await browser.close() }
})().catch(error => { console.error(error); process.exitCode = 1 })
