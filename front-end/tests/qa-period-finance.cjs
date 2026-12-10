const {chromium,expect}=require(process.env.PLAYWRIGHT_MODULE || 'C:/Users/Gabriel/AppData/Local/npm-cache/_npx/420ff84f11983ee5/node_modules/@playwright/test')
const fs=require('node:fs'),path=require('node:path')
const base=process.env.ERGON_TEST_URL || 'http://127.0.0.1:5193'
if(!['localhost','127.0.0.1'].includes(new URL(base).hostname))throw Error('Use servidor local')
const output=path.resolve(__dirname,'../../temp/tenant-verification/qa-period-finance')
const company={Id:1,Nome:'Aurora Assistência Técnica',Plano:'Premium',Ativo:true,ValorMensal:'500.00',Email:'contato@aurora.example',Documento:'73000000000100',Telefone:'19988887777',Endereco:'Rua Barão de Jaguara, 120',IdPlanoAssinatura:2}
const charge=(month=12,year=2026)=>({Id:1,Assistencia:company.Nome,AssistenciaId:1,Plano:'Premium',Mes:month,Ano:year,Valor:'500.00',Tipo:'Mensalidade',Complemento:'Mensalidade - dezembro/2026',Paga:false,Status:'Em aberto',DataVencimento:`${year}-${String(month).padStart(2,'0')}-15`})
;(async()=>{
 fs.mkdirSync(output,{recursive:true});let checks=0;const errors=[]
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe'})
 try{
  for(const width of [1440,390,320])for(const role of ['Master','Comum','Gerente']){
   const page=await browser.newPage({viewport:{width,height:1000},locale:'pt-BR',acceptDownloads:true})
   await page.clock.setFixedTime(new Date('2026-12-09T12:00:00-03:00'));page.on('pageerror',e=>errors.push(e.message))
   const manager=role==='Gerente';let generated=0;const requests=[]
   await page.addInitScript(s=>sessionStorage.setItem('ergon-admin',JSON.stringify(s)),{token:'qa',usuario:{id:1,kind:manager?'tenant':'admin',nome:'João Pedro Oliveira Nogueira',tipo:role,master:role==='Master',categoria:'Premium',assistenciaId:1,assistencia:company.Nome}})
   await page.route('**/api/**',async route=>{
    const url=new URL(route.request().url()),endpoint=url.pathname.replace(/^\/api/,''),method=route.request().method();requests.push({endpoint,method,search:url.search})
    const month=Number(url.searchParams.get('mes')||12),year=Number(url.searchParams.get('ano')||2026),due=`${year}-${String(month).padStart(2,'0')}-15`
    let json=[]
    if(method==='POST'){
     expect(endpoint).toBe('/cobrancas/gerar');expect(month).toBe(1);expect(year).toBe(2027);generated++;json={geradas:61,mes:month,ano:year}
    }else if(endpoint==='/resumo')json={assistencias:{Ativas:62},periodo:null}
    else if(endpoint==='/cobrancas')json=[charge(month,year)]
    else if(endpoint==='/cobrancas/periodo')json={Mes:month,Ano:year,Excluido:false,Total:1,Pagas:0,EmAberto:1,ValorTotal:'500.00',DataVencimento:due}
    else if(endpoint==='/cobrancas/projecao'){
     const rows=Array.from({length:62},(_,index)=>({Assistencia:index?'Assistência '+String(index).padStart(2,'0'):company.Nome,Plano:index%2?'Básico':'Premium',Valor:index%2?'300.00':'500.00',DataVencimento:due,Emitida:index===0}))
     json={Mes:month,Ano:year,DataVencimento:due,Emitidas:1,Novas:61,ValorEmitido:'500.00',ValorAGerar:'24300.00',ValorTotal:'24800.00',Total:62,PeriodoExcluido:false,Cobrancas:rows}
    }else if(endpoint==='/assistencias'||endpoint==='/assistencias/opcoes')json=[company]
    else if(endpoint==='/assistencias/1')json={...company,Cobrancas:[charge()]}
    else if(endpoint==='/planos')json=[{Id:1,Nome:'Básico',ValorMensal:'300.00',Ativo:true},{Id:2,Nome:'Premium',ValorMensal:'500.00',Ativo:true}]
    else if(endpoint==='/dashboard')json={mensal:[],porPlano:[]}
    else if(endpoint==='/administradores')json=[]
    else if(endpoint==='/operacao/mensalidades')json=month===12?[charge()]:[]
    else if(endpoint==='/operacao/resumo')json={osAbertas:0,porResponsavel:[],solicitacoesRecentes:[],aguardandoResposta:0}
    else if(endpoint==='/operacao/opcoes')json={clientes:[],usuarios:[],pecas:[],servicos:[]}
    else if(endpoint.startsWith('/operacao/'))json={itens:[],total:0}
    await route.fulfill({status:200,json})
   })
   await page.goto(base)
   if(manager){
    await page.getByLabel('Abrir menu do usuário').click();await page.getByRole('button',{name:'Financeiro',exact:true}).click()
    await expect(page.getByRole('heading',{name:'Financeiro',exact:true,level:1})).toBeVisible()
    await expect(page.getByRole('cell',{name:'15/12/2026',exact:true})).toBeVisible()
    await page.getByRole('button',{name:'Próximo mês',exact:true}).click()
    await expect(page.getByLabel('Período',{exact:true})).toHaveValue('2027-01')
    await expect(page.getByText('Nenhuma cobrança emitida neste período para esta assistência.')).toBeVisible()
    expect(requests.some(r=>r.endpoint==='/operacao/mensalidades'&&r.search==='?mes=1&ano=2027')).toBeTruthy();checks+=5
    await page.screenshot({path:path.join(output,`financeiro-${width}.png`),fullPage:true})
    await page.getByRole('navigation').getByRole('button',{name:'Clientes',exact:true}).click()
    const select=page.getByRole('combobox',{name:'Situação',exact:true});await select.click()
    const options=page.getByRole('listbox',{name:'Situação',exact:true});await expect(options).toBeVisible()
    await page.screenshot({path:path.join(output,`dropdown-gerente-${width}.png`),fullPage:true})
    await options.getByRole('option',{name:'Inativos',exact:true}).click();await expect(select).toHaveText('Inativos');checks+=2
   }else{
    await page.getByRole('navigation').getByRole('button',{name:'Cobranças',exact:true}).click()
    await page.getByRole('button',{name:'Próximo mês',exact:true}).click();await expect(page.getByLabel('Período',{exact:true})).toHaveValue('2027-01')
    await page.getByRole('button',{name:'Gerar cobranças',exact:true}).click()
    const dialog=page.getByRole('dialog',{name:'Revisar geração de cobranças',exact:true})
    await expect(dialog).toBeVisible();await expect(dialog.getByText('15/01/2027',{exact:true}).first()).toBeVisible();expect(generated).toBe(0)
    await page.screenshot({path:path.join(output,`confirmacao-${role}-${width}.png`),fullPage:true})
    await dialog.getByRole('button',{name:'Cancelar',exact:true}).click();expect(generated).toBe(0)
    await page.getByRole('button',{name:'Gerar cobranças',exact:true}).click()
    await dialog.getByRole('button',{name:'Confirmar geração',exact:true}).click();await expect(dialog).not.toBeVisible();expect(generated).toBe(1);checks+=6
    const pending=page.waitForEvent('download');await page.getByRole('button',{name:'Simular arrecadação',exact:true}).click()
    const download=await pending;await download.saveAs(path.join(output,`simulacao-${role}-${width}.pdf`));expect(generated).toBe(1);checks++
    await page.getByRole('navigation').getByRole('button',{name:'Assistências',exact:true}).click()
    const select=page.getByRole('combobox',{name:'Filtrar assistências',exact:true});await select.click()
    const options=page.getByRole('listbox',{name:'Filtrar assistências',exact:true})
    await expect(options).toHaveCSS('border-radius','11px')
    const bounds=await options.boundingBox();expect(bounds.x).toBeGreaterThanOrEqual(0);expect(bounds.x+bounds.width).toBeLessThanOrEqual(width)
    await page.screenshot({path:path.join(output,`dropdown-${role}-${width}.png`),fullPage:true})
    await select.press('End');await select.press('Enter');await expect(select).toHaveText('Todas');await expect(select).toBeFocused()
    await select.click();await select.press('Escape');await expect(options).not.toBeVisible();checks+=5
    await page.getByRole('button',{name:company.Nome,exact:true}).click();await expect(page.getByRole('button',{name:'Nova cobrança avulsa',exact:true})).toHaveCount(0)
    await page.getByRole('button',{name:'Editar dados',exact:true}).click()
    const plan=page.getByRole('combobox',{name:'Plano',exact:true});await plan.click()
    const planOptions=page.getByRole('listbox',{name:'Plano',exact:true});await expect(planOptions).toBeVisible();await planOptions.getByRole('option',{name:/^Básico/}).click();await expect(plan).toContainText('Básico');checks+=3
    await plan.click();await planOptions.getByRole('option',{name:'Selecione',exact:true}).click()
    await page.getByRole('dialog').getByRole('button',{name:'Salvar',exact:true}).click()
    await expect(plan).toHaveAttribute('aria-invalid','true');await expect(plan).toBeFocused()
    expect(requests.filter(r=>r.method==='PUT')).toHaveLength(0)
    await expect(planOptions).toBeVisible();await planOptions.getByRole('option',{name:/^Básico/}).click()
    await expect(plan).not.toHaveAttribute('aria-invalid','true');checks+=4
   }
   expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy()
   expect(await page.locator('select:visible').count()).toBe(0);checks+=2
   await page.close()
  }
  // Native required validation remains effective behind the styled form control.
  const page=await browser.newPage();await page.goto(base)
  await page.getByRole('combobox',{name:'Tipo de acesso',exact:true}).click()
  await page.getByRole('option',{name:'Assistência (gerente, técnico ou cliente)',exact:true}).click()
  await expect(page.getByRole('combobox',{name:'Tipo de acesso',exact:true})).toContainText('Assistência');checks++
  const pdf=await page.evaluate(async()=>{
   const {createProjectionPdf}=await import('/src/reportPdf.js')
   return createProjectionPdf({Mes:12,Ano:2026,ValorTotal:'0.00',Cobrancas:[]}).getNumberOfPages()
  });expect(pdf).toBe(1);checks++
  expect(errors).toEqual([])
  const report={resultado:'aprovado',verificacoes:checks,perfis:['Master','Comum','Gerente'],larguras:[1440,390,320],pdf:true,confirmacaoAntesDeGerar:true,filtroFinanceiro:true,dropdowns:true}
  fs.writeFileSync(path.join(output,'resultado.json'),JSON.stringify(report,null,2));console.log(JSON.stringify(report))
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
