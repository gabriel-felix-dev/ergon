// Exclusão real validada no PostgreSQL local por test_admin_charges.py.
// Este roteiro verifica seleção, escopo e confirmação com respostas simuladas.
const {chromium,expect}=require(process.env.PLAYWRIGHT_MODULE || 'playwright/test')
const fs=require('node:fs'),path=require('node:path')
const base=process.env.ERGON_TEST_URL || 'http://127.0.0.1:5193'
if(!['localhost','127.0.0.1'].includes(new URL(base).hostname))throw Error('Use servidor local')
const output=path.resolve(__dirname,'../../temp/tenant-verification/billing-selection-delete')
const names=['Aurora Assistência Técnica Campinas','Horizonte Assistência Técnica Santos','Prisma Assistência Técnica Salvador']
;(async()=>{
 const browser=await chromium.launch({headless:true,...(process.env.CHROME_PATH?{executablePath:process.env.CHROME_PATH}:{})})
 const errors=[];let checks=0
 async function makePage(width,master=true,race=false){
  const page=await browser.newPage({viewport:{width,height:1000},locale:'pt-BR'})
  await page.clock.setFixedTime(new Date('2026-12-08T12:00:00-03:00'))
  page.on('pageerror',e=>errors.push(e.message))
  const rows=names.map((name,index)=>({Id:index+1,AssistenciaId:index+1,Assistencia:name,Plano:'Premium',Valor:'500.00',Mes:12,Ano:2026,Paga:index===1,DataVencimento:'2027-01-15'}))
  rows.push({...rows[0],Id:4,Mes:11,DataVencimento:'2026-12-15'})
  const state={rows,requests:[]}
  await page.addInitScript(s=>sessionStorage.setItem('ergon-admin',JSON.stringify(s)),{token:'selection-test',usuario:{id:1,kind:'admin',nome:'Gabriel Felix',tipo:master?'Master':'Comum',master}})
  await page.route('**/api/**',async route=>{
   const url=new URL(route.request().url()),endpoint=url.pathname.replace(/^\/api/,''),method=route.request().method(),month=Number(url.searchParams.get('mes'))
   const current=state.rows.filter(row=>row.Mes===month)
   let json={},status=200
   if(method==='DELETE'){
    expect(endpoint).toBe('/cobrancas/selecionadas');expect(month).toBe(12)
    const body=route.request().postDataJSON()
    expect(body.confirmacaoPeriodo).toBe('12/2026')
    expect(body.ids.every(id=>id===1||id===3)).toBeTruthy()
    state.requests.push(body)
    if(race){status=409;json={erro:'A seleção contém cobrança(s) paga(s). Nenhuma cobrança foi excluída. Atualize a lista e selecione apenas cobranças em aberto.'}}
    else{state.rows=state.rows.filter(row=>!body.ids.includes(row.Id));json={excluidas:body.ids.length}}
   }else{
    expect(method).toBe('GET')
    if(endpoint==='/resumo')json={assistencias:{Ativas:3},periodo:null}
    else if(endpoint==='/assistencias/opcoes')json=names.map((name,index)=>({Id:index+1,Nome:name}))
    else if(endpoint==='/cobrancas')json=current.filter(row=>!url.searchParams.get('assistencia')||row.AssistenciaId===Number(url.searchParams.get('assistencia')))
    else if(endpoint==='/cobrancas/periodo')json={Mes:month,Ano:2026,Total:current.length,Pagas:current.filter(row=>row.Paga).length,EmAberto:current.filter(row=>!row.Paga).length,ValorTotal:String(current.length*500),Excluido:false,DataVencimento:'2027-01-15'}
   }
   await route.fulfill({status,json})
  })
  await page.goto(base)
  await page.getByRole('button',{name:'Ver pagamentos',exact:true}).click()
  return {page,state}
 }
 try{
  fs.mkdirSync(output,{recursive:true})
  for(const width of [1440,390]){
   const {page,state}=await makePage(width)
   const all=page.getByRole('checkbox',{name:'Selecionar todas as cobranças em aberto desta lista',exact:true})
   const select=index=>page.getByRole('checkbox',{name:`Selecionar cobrança de ${names[index]}`,exact:true})
   const remove=page.getByRole('button',{name:'Excluir selecionadas',exact:true})
   await expect(remove).toBeDisabled();await expect(select(1)).toBeDisabled()
   await select(0).check()
   await expect(page.getByRole('dialog')).toHaveCount(0)
   await expect(all).toHaveJSProperty('indeterminate',true)
   await all.check();await expect(select(0)).toBeChecked();await expect(select(2)).toBeChecked();await expect(select(1)).not.toBeChecked()
   await page.screenshot({path:path.join(output,`lista-${width}.png`),fullPage:true})
   await remove.click()
   let dialog=page.getByRole('dialog',{name:'Excluir cobranças selecionadas'})
   await expect(dialog).toContainText(names[0]);await expect(dialog).toContainText(names[2]);await expect(dialog).not.toContainText(names[1])
   const confirm=dialog.getByRole('button',{name:'Excluir definitivamente',exact:true})
   await expect(confirm).toBeDisabled()
   await dialog.getByLabel('Digite a competência para confirmar').fill('11/2026');await expect(confirm).toBeDisabled()
   await dialog.getByLabel('Digite a competência para confirmar').fill('12/2026');await expect(confirm).toBeEnabled()
   await page.screenshot({path:path.join(output,`confirmacao-${width}.png`),fullPage:true})
   await dialog.getByRole('button',{name:'Cancelar',exact:true}).click();expect(state.requests).toHaveLength(0)
   await page.getByRole('button',{name:'Filtrar por assistência',exact:true}).click()
   await page.getByRole('option',{name:names[0],exact:true}).click()
   await expect(remove).toBeDisabled();await all.check()
   await expect(page.getByText('1 selecionada(s)',{exact:true})).toBeVisible()
   await page.getByRole('button',{name:'Filtrar por assistência',exact:true}).click()
   await page.getByRole('option',{name:'Todas as assistências',exact:true}).click()
   await expect(remove).toBeDisabled()
   await all.check()
   await page.getByRole('combobox',{name:'Mês',exact:true}).selectOption('11')
   await expect(remove).toBeDisabled()
   await page.getByRole('combobox',{name:'Mês',exact:true}).selectOption('12')
   await expect(remove).toBeDisabled();await all.check();await remove.click()
   await dialog.getByLabel('Digite a competência para confirmar').fill('12/2026');await confirm.click()
   await expect(dialog).not.toBeVisible();expect(state.requests).toHaveLength(1)
   expect(state.requests[0].ids.sort()).toEqual([1,3])
   await expect(page.locator('tbody tr')).toHaveCount(1);await expect(select(1)).toBeDisabled();await expect(remove).toBeDisabled()
   await page.getByRole('navigation').getByRole('button',{name:'Cobranças',exact:true}).click()
   await page.getByRole('button',{name:'Excluir cobranças do período',exact:true}).click()
   await expect(page.getByRole('dialog')).toContainText('há 1 cobrança(s) paga(s)')
   expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy()
   await page.close();checks+=12
  }
  const common=await makePage(1440,false)
  await expect(common.page.getByRole('checkbox')).toHaveCount(0)
  await expect(common.page.getByRole('button',{name:'Excluir selecionadas',exact:true})).toHaveCount(0)
  await common.page.close();checks++
  const race=await makePage(1440,true,true)
  await race.page.getByRole('checkbox',{name:`Selecionar cobrança de ${names[0]}`,exact:true}).check()
  await race.page.getByRole('button',{name:'Excluir selecionadas',exact:true}).click()
  const dialog=race.page.getByRole('dialog',{name:'Excluir cobranças selecionadas'})
  await dialog.getByLabel('Digite a competência para confirmar').fill('12/2026')
  await dialog.getByRole('button',{name:'Excluir definitivamente',exact:true}).click()
  await expect(dialog.getByRole('alert')).toContainText('Nenhuma cobrança foi excluída')
  expect(race.state.rows).toHaveLength(4);await race.page.close();checks++
  expect(errors).toEqual([])
  console.log(JSON.stringify({resultado:'aprovado',checks,larguras:[1440,390],output}))
 }finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1})
