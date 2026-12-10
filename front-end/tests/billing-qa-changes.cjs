const {chromium,expect}=require(process.env.PLAYWRIGHT_MODULE || 'playwright/test')
const fs=require('node:fs'),path=require('node:path'),zlib=require('node:zlib')
const base=process.env.ERGON_TEST_URL || 'http://127.0.0.1:5193'
if(!['localhost','127.0.0.1'].includes(new URL(base).hostname))throw Error('Use servidor local')
const output=path.resolve(__dirname,'../../temp/tenant-verification/billing-qa-changes')
const company={Id:1,Nome:'Aurora Assistência Técnica Campinas',Plano:'Premium',Ativo:true,ValorMensal:'500.00',Email:'contato@aurora.example',Documento:'73000000000100',Telefone:'19988887777',Endereco:'Rua Barão de Jaguara, 120'}
const fixtures=[
 {Id:1,Tipo:'Mensalidade',Complemento:'Mensalidade - janeiro/2027',Paga:false,Status:'Em aberto',DataVencimento:'2027-01-15'},
 {Id:2,Tipo:'Avulsa',Complemento:'Suporte',Paga:false,Status:'Vencido',DataVencimento:'2026-12-15'},
 {Id:3,Tipo:'Avulsa',Complemento:'Revisão',Paga:true,Status:'Paga em atraso',DataVencimento:'2026-12-15',DataPagamento:'2026-12-16'},
 {Id:4,Tipo:'Avulsa',Complemento:'Visita '+ 'a'.repeat(240),Paga:true,Status:'Paga',DataVencimento:'2026-12-15',DataPagamento:'2026-12-15'},
].map(row=>({AssistenciaId:1,Assistencia:company.Nome,Plano:'Premium',Mes:12,Ano:2026,Valor:'500.00',...row}))
;(async()=>{
 fs.mkdirSync(output,{recursive:true})
 const browser=await chromium.launch({headless:true,...(process.env.CHROME_PATH?{executablePath:process.env.CHROME_PATH}:{})})
 const errors=[];let checks=0
 async function makePage(role,width){
  const page=await browser.newPage({viewport:{width,height:1000},locale:'pt-BR',acceptDownloads:true})
  await page.clock.setFixedTime(new Date('2026-12-20T12:00:00-03:00'))
  page.on('pageerror',e=>errors.push(e.message))
  const rows=fixtures.map(row=>({...row}))
  const manager=role==='Gerente'
  const usuario={id:1,kind:manager?'tenant':'admin',nome:'Priscila Carvalho Moreira',tipo:role,master:role==='Master',categoria:'Premium',assistenciaId:1,assistencia:company.Nome}
  await page.addInitScript(s=>sessionStorage.setItem('ergon-admin',JSON.stringify(s)),{token:'qa-billing',usuario})
  await page.route('**/api/**',async route=>{
   const endpoint=new URL(route.request().url()).pathname.replace(/^\/api/,''),method=route.request().method()
   let json=[]
   if(method==='POST'){
    expect(endpoint).toBe('/assistencias/1/cobrancas')
    const data=route.request().postDataJSON()
    expect(data.chaveCriacao).toMatch(/^[0-9a-f-]{36}$/)
    expect(data.dataVencimento).toBe('2026-12-05')
    expect(data.complemento).toBe(role==='Comum'?'':'Suporte extra')
    json={...fixtures[1],Id:5,Complemento:data.complemento,DataVencimento:data.dataVencimento}
    rows.push(json)
   }else if(method==='PUT'){
    expect(endpoint).toBe('/cobrancas/1')
    const data=route.request().postDataJSON()
    json=rows[0]={...rows[0],Complemento:data.complemento}
   }else{
    expect(method).toBe('GET')
    if(endpoint==='/resumo')json={assistencias:{Ativas:1},periodo:null}
    else if(endpoint==='/cobrancas' || endpoint==='/operacao/mensalidades')json=rows
    else if(/^\/cobrancas\/\d+$/.test(endpoint))json=rows.find(row=>row.Id===Number(endpoint.split('/').pop()))
    else if(endpoint==='/assistencias' || endpoint==='/assistencias/opcoes')json=[company]
    else if(endpoint==='/assistencias/1')json={...company,Cobrancas:rows}
    else if(endpoint==='/operacao/resumo')json={osAbertas:0,porResponsavel:[],solicitacoesRecentes:[],aguardandoResposta:0}
    else if(endpoint==='/operacao/opcoes')json={clientes:[],usuarios:[],pecas:[],servicos:[]}
   }
   await route.fulfill({status:method==='POST'?201:200,json})
  })
  await page.goto(base)
  return page
 }
 try{
  for(const width of [1440,390]){
   for(const role of ['Master','Comum','Gerente']){
    const page=await makePage(role,width)
    if(role==='Gerente'){
     await page.getByLabel('Abrir menu do usuário').click()
     await page.getByRole('button',{name:'Mensalidades da assinatura',exact:true}).click()
    }else await page.getByRole('button',{name:'Ver pagamentos',exact:true}).click()
    await expect(page.getByRole('columnheader',{name:'Complemento',exact:true})).toBeVisible()
    for(const status of ['Vencido','Paga em atraso','Paga','Em aberto'])await expect(page.getByRole('cell',{name:status,exact:true})).toBeVisible()
    await expect(page.getByRole('cell',{name:'Mensalidade - janeiro/2027',exact:true})).toBeVisible()
    await page.screenshot({path:path.join(output,`${role}-lista-${width}.png`),fullPage:true})
    checks+=5
    if(role!=='Gerente'){
     await page.getByRole('navigation').getByRole('button',{name:'Assistências',exact:true}).click()
     await page.getByRole('button',{name:company.Nome,exact:true}).click()
     await page.getByRole('button',{name:'Nova cobrança avulsa',exact:true}).click()
     const dialog=page.getByRole('dialog',{name:'Nova cobrança avulsa'})
     await expect(dialog.getByLabel('Complemento',{exact:true})).not.toHaveAttribute('required','')
     await dialog.getByLabel('Valor (R$)',{exact:true}).fill('125.50')
     await dialog.getByLabel('Data de vencimento',{exact:true}).fill('2026-12-05')
     if(role==='Master')await dialog.getByLabel('Complemento',{exact:true}).fill('Suporte extra')
     await page.screenshot({path:path.join(output,`${role}-avulsa-${width}.png`),fullPage:true})
     await dialog.getByRole('button',{name:'Criar cobrança',exact:true}).click()
     await expect(dialog).not.toBeVisible()
     await expect(page.locator('.history-charge')).toHaveCount(5)
     await page.locator('.history-charge').filter({hasText:'Mensalidade - janeiro/2027'}).click()
     const detail=page.getByRole('dialog')
     await detail.getByLabel('Complemento',{exact:true}).fill('Suporte')
     await detail.getByRole('button',{name:'Salvar alterações',exact:true}).click()
     await expect(detail).not.toBeVisible();checks+=4
     if(role==='Master'&&width===1440){
      await page.getByRole('navigation').getByRole('button',{name:'Relatórios',exact:true}).click()
      for(const format of ['CSV','PDF']){
       const pending=page.waitForEvent('download')
       await page.getByRole('button',{name:`Exportar Cobranças em ${format}`,exact:true}).click()
       const download=await pending,file=path.join(output,`qa-cobrancas.${format.toLowerCase()}`)
       await download.saveAs(file)
       let text=fs.readFileSync(file,format==='CSV'?'utf8':'latin1')
       if(format==='PDF')text=[...text.matchAll(/stream\r?\n([\s\S]*?)\r?\nendstream/g)].map(match=>{try{return zlib.inflateSync(Buffer.from(match[1],'latin1')).toString('latin1')}catch{return match[1]}}).join('\n')
       expect(text).toContain('Paga em atraso');expect(text).toContain('Suporte');checks++
      }
     }
    }
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy()
    await page.close()
   }
  }
  expect(errors).toEqual([])
  console.log(JSON.stringify({resultado:'aprovado',checks,perfis:['Master','Comum','Gerente'],larguras:[1440,390],output}))
 }finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1})
