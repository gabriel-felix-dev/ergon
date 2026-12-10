// Calendário já validado pela integração PostgreSQL; aqui verifica a apresentação.
const {chromium, expect} = require(process.env.PLAYWRIGHT_MODULE || 'playwright/test')
const fs = require('node:fs'), path = require('node:path')
const zlib = require('node:zlib')
const base = process.env.ERGON_TEST_URL || 'http://127.0.0.1:5193'
if (!['localhost','127.0.0.1'].includes(new URL(base).hostname)) throw Error('Use servidor local')
const output = path.resolve(__dirname, '../../temp/tenant-verification/billing-due-dates')
const company = {Id:1,Nome:'Aurora Assistência Técnica Campinas',Plano:'Premium',Ativo:true,ValorMensal:'500.00',Email:'contato@aurora.example',Documento:'73000000000100',Telefone:'19988887777',Endereco:'Rua Barão de Jaguara, 120'}
const charges = [
  {Id:1,AssistenciaId:1,Assistencia:company.Nome,Plano:'Premium',Mes:12,Ano:2026,Valor:'500.00',Paga:false,DataPagamento:null,DataVencimento:'2027-01-15'},
  {Id:2,AssistenciaId:1,Assistencia:company.Nome,Plano:'Premium',Mes:11,Ano:2026,Valor:'500.00',Paga:true,DataPagamento:'2026-12-12',DataVencimento:'2026-12-15'},
]
const period = {Mes:12,Ano:2026,Total:1,Pagas:0,Abertas:1,Recebido:'0',Pendente:'500',DataVencimento:'2027-01-15'}
;(async () => {
  fs.mkdirSync(output, {recursive:true})
  const browser = await chromium.launch({headless:true,...(process.env.CHROME_PATH ? {executablePath:process.env.CHROME_PATH}:{})})
  const errors = []
  let checks = 0
  async function makePage(manager, width) {
    const page = await browser.newPage({viewport:{width,height:1000},locale:'pt-BR',acceptDownloads:true})
    await page.clock.setFixedTime(new Date('2026-12-08T12:00:00-03:00'))
    page.on('pageerror', error => errors.push(error.message))
    const usuario = {id:1,nome:'Priscila Carvalho Moreira',tipo:manager?'Gerente':'Master',master:true,kind:manager?'tenant':'admin',categoria:'Premium',assistenciaId:1,assistencia:company.Nome}
    await page.addInitScript(session => sessionStorage.setItem('ergon-admin',JSON.stringify(session)), {token:'billing-test',usuario})
    await page.route('**/api/**', async route => {
      if (route.request().method() !== 'GET') throw Error('Este roteiro não grava dados')
      const url = new URL(route.request().url())
      const endpoint = url.pathname.replace(/^\/api/, '')
      let json = []
      if (endpoint === '/resumo') json = {assistencias:{Ativas:1},periodo:period}
      else if (endpoint === '/cobrancas') json = charges.filter(c => c.Mes === Number(url.searchParams.get('mes')) && c.Ano === Number(url.searchParams.get('ano')))
      else if (/^\/cobrancas\/\d+$/.test(endpoint)) json = charges.find(c => c.Id === Number(endpoint.split('/').pop()))
      else if (endpoint === '/cobrancas/projecao') json = {...period,Emitidas:1,Novas:0,ValorEmitido:500,ValorAGerar:0,ValorTotal:500}
      else if (endpoint === '/assistencias' || endpoint === '/assistencias/opcoes') json = [company]
      else if (endpoint === '/assistencias/1') json = {...company,Cobrancas:charges}
      else if (endpoint === '/dashboard') json = {mensal:[{...period,Recebido:0,Pendente:500}],porPlano:[{Plano:'Premium',Assistencias:1}]}
      else if (endpoint === '/operacao/mensalidades') json = charges
      else if (endpoint === '/operacao/resumo') json = {osAbertas:0,porResponsavel:[],novasSolicitacoes:0,atualizadasSolicitacoes:0,solicitacoesRecentes:[],aguardandoResposta:0}
      else if (endpoint === '/operacao/opcoes') json = {clientes:[],usuarios:[],pecas:[],servicos:[]}
      await route.fulfill({json})
    })
    await page.goto(base)
    return page
  }
  async function dueInModal(page, due = '15/01/2027') {
    await expect(page.getByRole('dialog')).toContainText(due)
    await page.getByRole('dialog').getByRole('button',{name:'Fechar',exact:true}).first().click()
    checks++
  }
  try {
    for (const width of [1440,390]) {
      const admin = await makePage(false,width)
      await expect(admin.locator('.period-panel')).toContainText('15/01/2027')
      await admin.getByRole('button',{name:'Ver pagamentos',exact:true}).click()
      await expect(admin.getByRole('columnheader',{name:'Data de vencimento'})).toBeVisible()
      await expect(admin.getByRole('cell',{name:'15/01/2027',exact:true})).toBeVisible()
      await admin.getByRole('cell',{name:'15/01/2027',exact:true}).scrollIntoViewIfNeeded()
      await admin.screenshot({path:path.join(output,`admin-lista-${width}.png`),fullPage:true})
      await admin.getByRole('button',{name:'Registrar pagamento',exact:true}).click()
      await dueInModal(admin)
      await admin.getByRole('button',{name:company.Nome,exact:true}).first().click()
      await dueInModal(admin)
      await admin.locator('.sidebar').getByRole('button',{name:'Assistências',exact:true}).click()
      await admin.getByRole('button',{name:company.Nome,exact:true}).click()
      await expect(admin.locator('.history-charge').first()).toContainText('Vencimento: 15/01/2027')
      await expect(admin.locator('.history-charge').last()).toContainText('Vencimento: 15/12/2026')
      await admin.locator('.history-charge').first().click()
      await dueInModal(admin)
      await admin.locator('.history-charge').last().click()
      await dueInModal(admin, '15/12/2026')
      await admin.locator('.sidebar').getByRole('button',{name:'Cobranças',exact:true}).click()
      await admin.getByRole('button',{name:'Simular arrecadação',exact:true}).click()
      await dueInModal(admin)
      if (width === 1440) {
        await admin.locator('.sidebar').getByRole('button',{name:'Relatórios',exact:true}).click()
        for (const format of ['CSV','PDF']) {
          const downloaded = admin.waitForEvent('download')
          await admin.getByRole('button',{name:`Exportar Cobranças em ${format}`,exact:true}).click()
          const download = await downloaded
          const file = path.join(output,`cobrancas.${format.toLowerCase()}`)
          await download.saveAs(file)
          if (format === 'CSV') {
            const content = fs.readFileSync(file,'utf8')
            expect(content).toContain('DataVencimento')
            expect(content).toContain('2027-01-15')
          } else {
            const pdf = fs.readFileSync(file).toString('latin1')
            const text = [...pdf.matchAll(/stream\r?\n([\s\S]*?)\r?\nendstream/g)].map(match => {
              try { return zlib.inflateSync(Buffer.from(match[1], 'latin1')).toString('latin1') }
              catch { return match[1] }
            }).join('\n')
            expect(text).toContain('Vencimento')
            expect(text).toContain('15/01/2027')
          }
          checks++
        }
      }
      const tenant = await makePage(true,width)
      await tenant.getByLabel('Abrir menu do usuário').click()
      await tenant.getByRole('button',{name:'Mensalidades da assinatura',exact:true}).click()
      await expect(tenant.getByRole('columnheader',{name:'Data de vencimento'})).toBeVisible()
      await expect(tenant.getByRole('cell',{name:'15/01/2027',exact:true})).toBeVisible()
      await tenant.getByRole('cell',{name:'15/01/2027',exact:true}).scrollIntoViewIfNeeded()
      await tenant.screenshot({path:path.join(output,`mensalidades-${width}.png`),fullPage:true})
      await tenant.getByRole('button',{name:'Registrar pagamento da mensalidade',exact:true}).click()
      await dueInModal(tenant)
      expect(await tenant.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy()
      checks += 6
      await tenant.close(); await admin.close()
    }
    expect(errors).toEqual([])
    console.log(JSON.stringify({resultado:'aprovado',checks,larguras:[1440,390],output}))
  } finally {
    await browser.close()
  }
})().catch(error => {console.error(error);process.exitCode=1})
