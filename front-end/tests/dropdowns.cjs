// Verificação visual e de teclado com respostas simuladas; não grava no sistema.
const {chromium,expect}=require(process.env.PLAYWRIGHT_MODULE || 'playwright/test')
const fs=require('node:fs'),path=require('node:path')
const base=process.env.ERGON_TEST_URL || 'http://127.0.0.1:5176'
if(!['localhost','127.0.0.1'].includes(new URL(base).hostname))throw Error('Use o servidor local de testes')
const output=path.resolve(__dirname,'../../temp/tenant-verification/dropdowns')
;(async()=>{
 const browser=await chromium.launch({headless:true,...(process.env.CHROME_PATH ? {executablePath:process.env.CHROME_PATH}:{})})
 const errors=[]
 const makePage=async(type)=>{
  const page=await browser.newPage({viewport:{width:1440,height:1000},locale:'pt-BR'})
  page.on('pageerror',e=>errors.push(e.message))
  const session={token:'dropdown-visual-test',usuario:{id:1,kind:type==='Master' ? 'admin':'tenant',nome:'Gabriel Miguel',tipo:type,master:type==='Master',categoria:'Premium',assistencia:'Assistência de teste'}}
  await page.addInitScript(s=>sessionStorage.setItem('ergon-admin',JSON.stringify(s)),session)
  const ticket={Id:1,Assunto:'Reposição de peças',Descricao:'Solicitação de teste',IdAutor:1,Autor:'Gabriel Miguel',Status:'Em aberto',Ativo:true,Respostas:[]}
  await page.route('**/api/**',async route=>{
   const url=new URL(route.request().url()),endpoint=url.pathname.replace(/^\/api/,'')
   let result={}
   if(endpoint==='/assistencias/opcoes'){
    const search=url.searchParams.get('busca') || ''
    if(search==='erro')return route.fulfill({status:500,json:{erro:'Falha de teste na pesquisa'}})
    result=[{Id:1,Nome:'Wayne Tech'},{Id:2,Nome:'Assistência com um nome longo para testar a quebra das opções no celular'}].filter(item=>item.Nome.toLowerCase().includes(search.toLowerCase()))
   }else if(endpoint==='/cobrancas' || endpoint==='/assistencias' || endpoint==='/administradores')result=[]
   else if(endpoint==='/operacao/opcoes')result={clientes:[{Id:1,Nome:'Cliente de teste'}],usuarios:[{Id:1,Nome:'Gabriel Miguel'}],pecas:[],servicos:[]}
   else if(endpoint==='/operacao/resumo')result={osAbertas:0,porResponsavel:[],novasSolicitacoes:0,atualizadasSolicitacoes:0,solicitacoesRecentes:[],aguardandoResposta:0}
   else if(endpoint==='/operacao/solicitacoes/sincronizacao')result={versao:'fixture'}
   else if(endpoint==='/operacao/solicitacoes/1')result=ticket
   else if(endpoint==='/operacao/dispositivos' && url.searchParams.has('cliente'))result=[]
   else if(endpoint.startsWith('/operacao/'))result={itens:endpoint==='/operacao/solicitacoes' ? [ticket]:[],total:endpoint==='/operacao/solicitacoes' ? 1:0}
   await route.fulfill({json:result})
  })
  await page.goto(base)
  return page
 }
 const contained=async(locator,width)=>{
  const bounds=await locator.boundingBox()
  expect(bounds.x).toBeGreaterThanOrEqual(0)
  expect(bounds.x+bounds.width).toBeLessThanOrEqual(width)
 }
 try{
  fs.mkdirSync(output,{recursive:true})
  const admin=await makePage('Master')
  await admin.getByRole('button',{name:'Ver pagamentos',exact:true}).click()
  const filter=admin.getByRole('button',{name:'Filtrar por assistência'})
  const search=admin.getByLabel('Pesquisar assistências por nome')
  await filter.focus();await admin.keyboard.press('ArrowDown')
  await expect(search).toBeFocused()
  await expect(admin.getByRole('option',{name:'Wayne Tech',exact:true})).toBeVisible()
  await search.fill('Wayne')
  await expect(admin.getByRole('listbox',{name:'Assistências'}).getByRole('option')).toHaveCount(2)
  await admin.keyboard.press('ArrowDown');await admin.keyboard.press('ArrowDown');await admin.keyboard.press('Enter')
  await expect(filter).toContainText('Wayne Tech')
  await expect(filter).toBeFocused();await expect(filter).toHaveAttribute('aria-expanded','false')
  await filter.click();await expect(admin.getByRole('option',{name:'Wayne Tech',exact:true})).toHaveAttribute('aria-selected','true')
  await admin.keyboard.press('Escape');await expect(filter).toBeFocused()
  await filter.click();await admin.getByRole('heading',{name:'Lista de pagamentos'}).click()
  await expect(filter).toHaveAttribute('aria-expanded','false')
  await filter.click();await search.fill('sem resultado')
  await expect(admin.getByText('Nenhuma assistência encontrada.',{exact:true})).toBeVisible()
  await search.fill('erro');await expect(admin.getByRole('alert')).toHaveText('Falha de teste na pesquisa')
  await search.fill('');await expect(admin.getByRole('listbox',{name:'Assistências'}).getByRole('option')).toHaveCount(3)
  await admin.getByRole('option',{name:'Todas as assistências',exact:true}).click()
  await expect(filter).toContainText('Todas as assistências')
  for(const width of [1440,390,320]){
   await admin.setViewportSize({width,height:900});await filter.click()
   await expect(admin.getByRole('listbox',{name:'Assistências'}).getByRole('option')).toHaveCount(3)
   await contained(admin.locator('.admin-assistance-options'),width)
   await admin.screenshot({path:path.join(output,`pagamentos-${width}.png`),fullPage:true})
   await admin.keyboard.press('Escape')
  }
  // Período, pesquisa e menus de filtros compartilham a altura e a borda.
  await admin.setViewportSize({width:1440,height:1000})
  const periodStyle=await admin.getByLabel('Período',{exact:true}).evaluate(el=>{
   const css=getComputedStyle(el);return {height:el.getBoundingClientRect().height,radius:css.borderRadius}
  })
  expect(periodStyle.height).toBe(46)
  await admin.getByRole('navigation').getByRole('button',{name:'Assistências',exact:true}).click()
  const assistance=admin.getByRole('combobox',{name:'Filtrar assistências'})
  expect(await assistance.evaluate(el=>{
   const css=getComputedStyle(el);return {height:el.getBoundingClientRect().height,radius:css.borderRadius}
  })).toEqual(periodStyle)
  await assistance.focus()
  await expect(assistance).toBeFocused()
  await assistance.press('ArrowDown')
  await expect(admin.getByRole('listbox',{name:'Filtrar assistências'})).toBeVisible()
  await assistance.press('Escape')
  for(const type of ['Gerente','Tecnico','Cliente','Master']){
   const page=type==='Master' ? admin:await makePage(type)
   for(const width of [1440,390,320]){
    await page.setViewportSize({width,height:900})
    await page.getByLabel('Abrir menu do usuário').click()
    await expect(page.getByRole('button',{name:'Sair',exact:true})).toBeVisible()
    await contained(page.locator('.user-menu .dropdown'),width)
    expect(await page.locator('.user-menu .dropdown button').evaluateAll(items=>items.every(item=>{
     const range=document.createRange();range.selectNodeContents(item);return range.getClientRects().length===1
    }))).toBe(true)
    if(type==='Gerente')await page.screenshot({path:path.join(output,`usuario-${width}.png`)})
    await page.keyboard.press('Escape')
   }
   if(type==='Gerente'){
    await page.setViewportSize({width:1440,height:1000})
    await page.getByRole('navigation').getByRole('button',{name:'Ordens de serviço',exact:true}).click()
    await page.getByRole('button',{name:'Gerar OS',exact:true}).click()
    let dialog=page.getByRole('dialog')
    const client=dialog.getByRole('combobox',{name:'Cliente',exact:true})
    await client.click()
    await page.getByRole('option',{name:'Cliente de teste',exact:true}).click()
    await expect(client).toContainText('Cliente de teste');expect(errors).toEqual([])
    await page.screenshot({path:path.join(output,'formulario-os.png')})
    await dialog.getByRole('button',{name:'Cancelar',exact:true}).click()
    await page.getByRole('navigation').getByRole('button',{name:'Solicitações',exact:true}).click()
    await page.getByRole('button',{name:'Ver respostas',exact:true}).click()
    for(const width of [1440,390,320]){
     await page.setViewportSize({width,height:900})
     const status=dialog.getByRole('button',{name:'Status da solicitação'})
     await status.click()
     const selected=dialog.getByRole('menuitemradio',{name:'Em aberto',exact:true})
     await expect(selected).toBeFocused()
     await page.keyboard.press('End')
     await expect(dialog.getByRole('menuitemradio',{name:'Cancelada',exact:true})).toBeFocused()
     await contained(dialog.getByRole('menu',{name:'Opções de status'}),width)
     await page.screenshot({path:path.join(output,`status-${width}.png`)})
     await page.keyboard.press('Escape')
     await expect(status).toBeFocused();await expect(dialog).toBeVisible()
    }
   }
   if(type!=='Master')await page.close()
  }
  expect(errors).toEqual([])
  console.log(JSON.stringify({searchAndSelection:'ok',keyboard:'ok',outsideAndEscape:'ok',responsive:[320,390,1440],roles:['Master','Gerente','Tecnico','Cliente'],sharedSelects:'ok',requestStatus:'ok'}))
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
