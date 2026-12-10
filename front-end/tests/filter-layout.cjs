// Conferência visual somente leitura, com sessões de QA fornecidas em arquivo privado.
const {chromium,expect}=require(process.env.PLAYWRIGHT_MODULE || 'playwright/test')
const fs=require('node:fs'),path=require('node:path')
const base=process.env.ERGON_TEST_URL || 'http://127.0.0.1:5198'
const sessions=JSON.parse(fs.readFileSync(process.env.ERGON_TEST_SESSIONS,'utf8'))
const output=path.resolve(process.env.ERGON_TEST_OUTPUT || 'temp/tenant-verification/filter-layout')
const widths=[1920,1366,768,390,320]
const profiles={
  gerente:[['Ordens de serviço','nav'],['Solicitações','nav'],['Clientes','nav'],['Peças','nav'],['Serviços','nav'],['Receitas','nav'],['Despesas','nav'],['Fornecedores','supplier'],['Usuários','menu'],['Financeiro','menu'],['Dashboard','nav'],['Relatórios','nav']],
  admin:[['Assistências','nav'],['Cobranças','nav'],['Lista de pagamentos','payments'],['Usuários','menu'],['Dashboard','nav'],['Relatórios','nav']],
}
;(async()=>{
  fs.mkdirSync(output,{recursive:true})
  const browser=await chromium.launch({headless:true,...(process.env.CHROME_PATH ? {executablePath:process.env.CHROME_PATH}:{})})
  const errors=[],results=[]
  try {
    for(const [profile,views] of Object.entries(profiles)) {
      const context=await browser.newContext({viewport:{width:1920,height:1080},locale:'pt-BR'})
      const page=await context.newPage()
      page.on('pageerror',e=>errors.push(e.message))
      await page.route('**/api/**',route=>{
        if(!['GET','OPTIONS'].includes(route.request().method()))throw Error('Conferência restrita à leitura')
        return route.continue()
      })
      await page.addInitScript(session=>sessionStorage.setItem('ergon-admin',JSON.stringify(session)),sessions[profile])
      await page.goto(base)
      await expect(page.locator('.sidebar')).toBeVisible({timeout:45000})
      for(const [view,source] of views) {
        await page.setViewportSize({width:1920,height:1080})
        if(source==='menu') {
          await page.getByLabel('Abrir menu do usuário').click()
          await page.locator('.user-menu .dropdown').getByRole('button',{name:view,exact:true}).click()
        } else if(source==='supplier') {
          await page.locator('.sidebar').getByRole('button',{name:'Peças',exact:true}).click()
          await page.getByRole('button',{name:'Fornecedores',exact:true}).click()
        } else if(source==='payments') {
          await page.locator('.sidebar').getByRole('button',{name:'Cobranças',exact:true}).click()
          await page.getByRole('button',{name:'Ver lista de pagamentos',exact:true}).click()
        } else await page.locator('.sidebar').getByRole('button',{name:view,exact:true}).click()
        await expect(page.locator('main h1')).toHaveText(view,{timeout:45000})
        await expect(page.locator('main[aria-busy=true]')).toHaveCount(0,{timeout:45000})
        await expect(page.getByText('Carregando…',{exact:true})).toHaveCount(0,{timeout:45000})
        if(profile==='admin' && ['Assistências','Usuários'].includes(view))
          await expect(page.locator('.panel-head:has(> .filters) h2')).toHaveText(/^\d+\s+/, {timeout:45000})
        await expect(page.locator('.alert.error')).toHaveCount(0)
        if(profile==='gerente' && view==='Ordens de serviço') {
          const status=page.getByRole('combobox',{name:'Status',exact:true})
          const before=(await status.boundingBox()).width
          await status.click()
          await page.getByRole('option',{name:'Concluída - aguardando pagamento',exact:true}).click()
          await expect.poll(async()=>Math.abs((await status.boundingBox()).width-before)).toBeLessThan(1)
          await status.click()
          await page.getByRole('option',{name:'Todos os status',exact:true}).click()
        }
        for(const width of widths) {
          await page.setViewportSize({width,height:1080})
          if(profile==='gerente' && view==='Ordens de serviço' && width===390) {
            const status=page.getByRole('combobox',{name:'Status',exact:true})
            await status.scrollIntoViewIfNeeded()
            const scroll=await page.evaluate(()=>scrollY)
            await status.click()
            await status.press('End')
            expect(await page.evaluate(()=>scrollY),'Abrir opções não desloca a página').toBe(scroll)
            const menu=await page.getByRole('listbox',{name:'Status',exact:true}).boundingBox()
            expect(menu.x).toBeGreaterThanOrEqual(0)
            expect(menu.x+menu.width).toBeLessThanOrEqual(width)
            expect(menu.y).toBeGreaterThanOrEqual(0)
            expect(menu.y+menu.height).toBeLessThanOrEqual(1080)
            await status.press('Escape')
          }
          const fields=await page.locator('main .filter-field').evaluateAll(nodes=>nodes.map(node=>{
            const rect=node.getBoundingClientRect()
            const control=node.querySelector('input:not([hidden]),.dropdown-trigger')
            const input=control?.getBoundingClientRect()
            const label=node.querySelector(':scope > span:first-child')
            const labelBox=label.getBoundingClientRect()
            const bar=node.closest('.filters,.billing-list-controls,.panel')?.getBoundingClientRect()
            return {label:label.textContent,width:rect.width,height:rect.height,top:rect.top,x:rect.x,right:rect.right,
              controlHeight:input?.height,controlBottom:input?.bottom,controlTop:input?.top,
              labelWidth:labelBox.width,labelHeight:labelBox.height,
              barRight:bar?.right,barLeft:bar?.left}
          }))
          for(const field of fields) {
            expect(field.controlHeight,`${profile}/${view}/${width}/${field.label}: altura`).toBe(46)
            expect(field.height,`${profile}/${view}/${width}/${field.label}: filtro sem linha de título`).toBe(46)
            expect(field.controlTop,`${profile}/${view}/${width}/${field.label}: sem espaço reservado para título`).toBe(field.top)
            expect(field.labelWidth,`${profile}/${view}/${width}/${field.label}: título apenas acessível`).toBeLessThanOrEqual(1)
            expect(field.labelHeight).toBeLessThanOrEqual(1)
            expect(field.right,`${profile}/${view}/${width}/${field.label}: largura`).toBeLessThanOrEqual(width+1)
            expect(field.x).toBeGreaterThanOrEqual(0)
            expect(field.right).toBeLessThanOrEqual(field.barRight+1)
            if(width<=640 && fields.length>1 && view!=='Relatórios')
              expect(field.width,`${view}: filtros com largura uniforme no celular`).toBeCloseTo(fields[0].width,0)
          }
          const counters=await page.locator('main .panel-head:has(> .filters)').evaluateAll(headers=>headers.map(header=>{
            const count=header.querySelector('h2').getBoundingClientRect()
            const controls=[...header.querySelectorAll('.filters input:not([hidden]),.filters .dropdown-trigger')]
              .map(control=>control.getBoundingClientRect())
            const sameRow=controls.filter(control=>count.top<control.bottom && count.bottom>control.top)
            const bounds=header.getBoundingClientRect()
            return {text:header.querySelector('h2').textContent,left:count.left,headerLeft:bounds.left,
              center:count.top+count.height/2,
              controlCenters:sameRow.map(control=>control.top+control.height/2),
              bottom:count.bottom,filtersTop:header.querySelector('.filters').getBoundingClientRect().top}
          }))
          for(const counter of counters) {
            expect(counter.left,`${profile}/${view}/${width}: contador alinhado à esquerda`).toBeCloseTo(counter.headerLeft,0)
            for(const center of counter.controlCenters)
              expect(Math.abs(counter.center-center),`${profile}/${view}/${width}: contador centralizado com os controles`).toBeLessThanOrEqual(1)
            if(!counter.controlCenters.length)
              expect(counter.bottom,`${profile}/${view}/${width}: contador acima dos filtros quando há quebra`).toBeLessThanOrEqual(counter.filtersTop)
          }
          const overflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1)
          expect(overflow,`${profile}/${view}/${width}: página sem rolagem horizontal`).toBe(false)
          if([1920,390].includes(width))await page.screenshot({path:path.join(output,`${profile}-${view.normalize('NFD').replace(/[\u0300-\u036f]/g,'').replaceAll(' ','-')}-${width}.png`)})
          results.push({profile,view,width,fields,counters})
        }
        console.log(`${profile}: ${view} conferida em ${widths.length} larguras.`)
      }
      await context.close()
    }
    expect(errors).toEqual([])
    fs.writeFileSync(path.join(output,'resultados.json'),JSON.stringify({screens:results.length,errors,results},null,2))
    console.log(`Concluídas ${results.length} conferências de layout, somente leitura.`)
  } finally {await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1})
