// Lifecycle in the UI; permissions, transactions and actual deletes are also
// verified against disposable local PostgreSQL by test_admin_charges.py.
const {chromium,expect}=require(process.env.PLAYWRIGHT_MODULE || 'C:/Users/Gabriel/AppData/Local/npm-cache/_npx/420ff84f11983ee5/node_modules/@playwright/test')
const fs=require('node:fs'),path=require('node:path')
const base=process.env.ERGON_TEST_URL || 'http://127.0.0.1:5193'
if(!['localhost','127.0.0.1'].includes(new URL(base).hostname))throw Error('Use servidor local')
const output=path.resolve(__dirname,'../../temp/tenant-verification/billing-period-delete')
;(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe'})
 const errors=[];let cycles=0
 async function makePage(width,master=true,race=false){
  const page=await browser.newPage({viewport:{width,height:1000},locale:'pt-BR'})
  await page.clock.setFixedTime(new Date('2026-12-09T12:00:00-03:00'))
  page.on('pageerror',e=>errors.push(e.message))
  const state={count:3,deletes:0,generations:0}
  await page.addInitScript(s=>sessionStorage.setItem('ergon-admin',JSON.stringify(s)),{token:'period-delete-ui-test',usuario:{id:1,kind:'admin',nome:'Gabriel Felix',tipo:master?'Master':'Comum',master}})
  await page.route('**/api/**',async route=>{
   const url=new URL(route.request().url()),endpoint=url.pathname.replace(/^\/api/,''),method=route.request().method(),month=Number(url.searchParams.get('mes'))
   const count=month===11?state.count:3,due=`2026-${String(month||12).padStart(2,'0')}-15`
   let json={},status=200
   if(method==='DELETE'){
    expect(master).toBe(true);expect(endpoint).toBe('/cobrancas/periodo')
    expect(month).toBe(11);expect(url.searchParams.get('ano')).toBe('2026')
    expect(route.request().postDataJSON()).toEqual({confirmacaoPeriodo:'11/2026'})
    if(race){status=409;json={erro:'Não é possível excluir o período: há 1 cobrança(s) paga(s). Nenhuma cobrança foi excluída.'}}
    else{state.deletes++;json={excluidas:state.count,mes:11,ano:2026};state.count=0}
   }else if(method==='POST'){
    expect(endpoint).toBe('/cobrancas/gerar');expect(month).toBe(11)
    state.generations++;const created=state.count?0:2;state.count+=created;json={geradas:created,mes:11,ano:2026}
   }else{
    expect(method).toBe('GET')
    if(endpoint==='/resumo')json={assistencias:{Ativas:2},periodo:null}
    else if(endpoint==='/cobrancas/periodo')json={Mes:month,Ano:2026,Total:count,Pagas:month===12?1:0,EmAberto:month===12?2:count,ValorTotal:String(count*500),Excluido:false,DataVencimento:due}
    else if(endpoint==='/cobrancas')json=count?[1,2].map(id=>({Id:id,Mes:month,Ano:2026,Assistencia:'Assistência '+id,Plano:'Premium',Valor:'500.00',Paga:month===12&&id===1,DataVencimento:due})):[]
    else if(endpoint==='/cobrancas/projecao')json={Mes:month,Ano:2026,Emitidas:count?2:0,Novas:count?0:2,Total:2,ValorEmitido:count?1000:0,ValorAGerar:count?0:1000,ValorTotal:1000,PeriodoExcluido:false,DataVencimento:due,Cobrancas:[1,2].map(id=>({Assistencia:'Assistência '+id,Plano:'Premium',Valor:'500.00',Emitida:!!count,DataVencimento:due}))}
   }
   await route.fulfill({status,json})
  })
  await page.goto(base)
  await page.getByRole('navigation').getByRole('button',{name:'Cobranças',exact:true}).click()
  return {page,state}
 }
 try{
  fs.mkdirSync(output,{recursive:true})
  for(const width of [1440,390,320]){
   const {page,state}=await makePage(width)
   const open=page.getByRole('button',{name:'Excluir cobranças do período',exact:true})
   await expect(open).toBeEnabled();await open.click()
   let dialog=page.getByRole('dialog',{name:'Excluir cobranças do período'})
   await expect(dialog).toContainText('há 1 cobrança(s) paga(s)')
   await expect(dialog.getByRole('button',{name:'Excluir definitivamente'})).toBeDisabled()
   await dialog.getByRole('button',{name:'Cancelar',exact:true}).click()
   expect(state.deletes).toBe(0)
   await page.getByLabel('Período',{exact:true}).fill('2026-11')
   await expect(page.getByRole('heading',{name:'Nov de 2026'})).toBeVisible()
   for(let cycle=0;cycle<2;cycle++){
    await expect(open).toBeEnabled();await open.click()
    dialog=page.getByRole('dialog',{name:'Excluir cobranças do período'})
    await expect(dialog).toContainText('11/2026')
    await expect(dialog).toContainText('incluindo registros ocultos')
    await expect(dialog).toContainText('você poderá gerar novas cobranças')
    const confirm=dialog.getByRole('button',{name:'Excluir definitivamente',exact:true})
    await expect(confirm).toBeDisabled()
    await dialog.getByLabel('Digite a competência para confirmar').fill('12/2026')
    await expect(confirm).toBeDisabled()
    await dialog.getByLabel('Digite a competência para confirmar').fill('11/2026')
    await expect(confirm).toBeEnabled()
    if(cycle===0)await page.screenshot({path:path.join(output,`confirmacao-${width}.png`),fullPage:true})
    await confirm.click();await expect(dialog).not.toBeVisible()
    expect(state.deletes).toBe(cycle+1);expect(state.count).toBe(0)
    await expect(open).toBeDisabled()
    await expect(page.getByText(/Você pode gerar novamente as cobranças deste período/)).toBeVisible()
    const generate=page.getByRole('button',{name:'Gerar cobranças',exact:true})
    await expect(generate).toBeEnabled();await generate.click()
    const review=page.getByRole('dialog',{name:'Revisar geração de cobranças',exact:true})
    await expect(review.getByText('15/11/2026',{exact:true}).first()).toBeVisible()
    const submit=review.getByRole('button',{name:'Confirmar geração',exact:true})
    await expect(submit).toBeEnabled();expect(state.generations).toBe(cycle)
    if(cycle===0){
     await review.getByRole('button',{name:'Cancelar',exact:true}).click();expect(state.generations).toBe(0)
     await generate.click();await expect(submit).toBeEnabled()
     await page.screenshot({path:path.join(output,`regeneracao-${width}.png`),fullPage:true})
    }
    await submit.click();await expect(review).not.toBeVisible()
    expect(state.generations).toBe(cycle+1);expect(state.count).toBe(2)
    await expect(open).toBeEnabled();cycles++
   }
   expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy()
   await page.close()
  }
  const common=await makePage(1440,false)
  await expect(common.page.getByRole('button',{name:'Excluir cobranças do período',exact:true})).toHaveCount(0)
  await common.page.close()
  const race=await makePage(1440,true,true)
  await race.page.getByLabel('Período',{exact:true}).fill('2026-11')
  await race.page.getByRole('button',{name:'Excluir cobranças do período',exact:true}).click()
  const dialog=race.page.getByRole('dialog',{name:'Excluir cobranças do período'})
  await dialog.getByLabel('Digite a competência para confirmar').fill('11/2026')
  await dialog.getByRole('button',{name:'Excluir definitivamente',exact:true}).click()
  await expect(dialog.getByRole('alert')).toContainText('Nenhuma cobrança foi excluída')
  expect(race.state.count).toBe(3);expect(race.state.deletes).toBe(0)
  await race.page.close();expect(errors).toEqual([])
  const report={resultado:'aprovado',ciclos_excluir_regenerar:cycles,master_pode_excluir:true,comum_nao_pode_excluir:true,pagamentos_protegidos:true,larguras:[1440,390,320]}
  fs.writeFileSync(path.join(output,'regeneracao-resultado.json'),JSON.stringify(report,null,2));console.log(JSON.stringify(report))
 }finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1})
