// Confere rótulos nos formulários reais, sem salvar dados ou enviar convites.
const {chromium,expect}=require(process.env.PLAYWRIGHT_MODULE || 'playwright/test')
const fs=require('node:fs'),path=require('node:path')
const base=process.env.ERGON_TEST_URL || 'http://127.0.0.1:5198'
const sessions=JSON.parse(fs.readFileSync(process.env.ERGON_TEST_SESSIONS,'utf8'))
const output=path.resolve(process.env.ERGON_TEST_OUTPUT || 'temp/tenant-verification/field-label-forms')
const widths=[1440,768,390,320]
const cases={
  gerente:[['Ordens de serviço','nav','Gerar OS'],['Solicitações','nav','Nova solicitação'],
    ['Clientes','nav','Cadastrar'],['Peças','nav','Cadastrar'],['Serviços','nav','Cadastrar'],
    ['Receitas','nav','Cadastrar'],['Despesas','nav','Cadastrar'],['Fornecedores','supplier','Cadastrar'],
    ['Usuários','menu','Convidar usuários'],['Alterar dados','menu'],['Minha assistência','menu'],['Alterar senha','menu']],
  admin:[['Alterar dados','menu'],['Alterar senha','menu'],['Assistências','nav','+ Convidar assistência'],
    ['Usuários','menu','+ Convidar administrador'],['Planos','menu','+ Novo plano'],['Administradores','edit-admin']],
  cliente:[['Dispositivos','nav','Cadastrar'],['Alterar dados','menu'],['Alterar senha','menu']],
}
;(async()=>{
  fs.mkdirSync(output,{recursive:true})
  const browser=await chromium.launch({headless:true,...(process.env.CHROME_PATH ? {executablePath:process.env.CHROME_PATH}:{})})
  const results=[],errors=[]
  async function inspect(page,description) {
    for(const width of widths) {
      await page.setViewportSize({width,height:1080})
      const fields=await page.locator('.field').evaluateAll(nodes=>nodes.flatMap(node=>{
        const label=node.querySelector(':scope > span:not(.select-control),:scope > label')
        const control=node.querySelector('input:not([hidden]),textarea,.dropdown-trigger')
        if(!label || !control || !label.getClientRects().length || !control.getClientRects().length)return []
        const text=document.createRange();text.selectNodeContents(label)
        const title=text.getBoundingClientRect(),bounds=label.getBoundingClientRect(),input=control.getBoundingClientRect()
        const css=getComputedStyle(control)
        return [{label:label.textContent,titleLeft:title.left,titleRight:title.right,fieldRight:input.right,
          textLeft:input.left+parseFloat(css.borderLeftWidth)+parseFloat(css.paddingLeft),
          gap:input.top-bounds.bottom,lineHeight:getComputedStyle(label).lineHeight}]
      }))
      expect(fields.length,description+': campos visíveis').toBeGreaterThan(0)
      for(const field of fields) {
        expect(Math.abs(field.titleLeft-field.textLeft),`${description}/${width}/${field.label}: título alinhado ao texto`).toBeLessThanOrEqual(1)
        expect(field.gap,`${description}/${width}/${field.label}: espaço abaixo do título`).toBe(8)
        expect(field.lineHeight).toBe('20px')
        expect(field.titleRight,`${description}/${width}/${field.label}: título cabe no campo`).toBeLessThanOrEqual(field.fieldRight+1)
      }
      expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),description+': sem rolagem horizontal').toBe(true)
      if([1440,390].includes(width))await page.screenshot({path:path.join(output,`${description.normalize('NFD').replace(/[\u0300-\u036f]/g,'').replaceAll(' ','-')}-${width}.png`)})
      results.push({description,width,fields})
    }
    console.log('Rótulos conferidos: '+description)
  }
  try {
    for(const [profile,forms] of Object.entries(cases)) {
      const context=await browser.newContext({viewport:{width:1440,height:1080},locale:'pt-BR'})
      const page=await context.newPage()
      page.on('pageerror',error=>errors.push(error.message))
      await page.route('**/api/**',route=>{
        if(!['GET','OPTIONS'].includes(route.request().method()))throw Error('Conferência limitada à leitura')
        return route.continue()
      })
      await page.addInitScript(session=>sessionStorage.setItem('ergon-admin',JSON.stringify(session)),sessions[profile])
      await page.goto(base)
      await expect(page.locator('.sidebar')).toBeVisible({timeout:45000})
      for(const [label,source,action] of forms) {
        await page.setViewportSize({width:1440,height:1080})
        if(source==='menu' || source==='edit-admin') {
          await page.getByLabel('Abrir menu do usuário').click()
          await page.locator('.user-menu .dropdown').getByRole('button',{name:source==='edit-admin'?'Usuários':label,exact:true}).click()
        } else if(source==='supplier') {
          await page.locator('.sidebar').getByRole('button',{name:'Peças',exact:true}).click()
          await page.getByRole('button',{name:'Fornecedores',exact:true}).click()
        } else await page.locator('.sidebar').getByRole('button',{name:label,exact:true}).click()
        await expect(page.locator('main[aria-busy=true]')).toHaveCount(0,{timeout:45000})
        if(source==='edit-admin')await page.getByRole('button',{name:'Editar',exact:true}).first().click()
        if(action)await page.getByRole('button',{name:action,exact:true}).click()
        await expect(page.locator('.field').first()).toBeVisible({timeout:45000})
        await inspect(page,profile+' '+label)
        const modal=page.getByRole('dialog')
        if(await modal.count())await modal.getByRole('button',{name:'Cancelar',exact:true}).click()
      }
      await context.close()
    }
    const page=await browser.newPage({locale:'pt-BR'})
    await page.goto(base)
    await inspect(page,'Login')
    await page.getByRole('button',{name:'Esqueceu sua senha?',exact:true}).click()
    await inspect(page,'Recuperação de senha')
    await page.close()
    expect(errors).toEqual([])
    fs.writeFileSync(path.join(output,'resultados.json'),JSON.stringify({screens:results.length,errors,results},null,2))
    console.log(`Concluídas ${results.length} conferências de formulários.`)
  } finally {await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1})
