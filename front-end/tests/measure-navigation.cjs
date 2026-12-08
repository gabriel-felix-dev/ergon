// Medição online somente de leitura. Sessão JSON em arquivo privado.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright/test')
const fs = require('node:fs')
const base = process.env.ERGON_MEASURE_URL
const sessionFile = process.env.ERGON_MEASURE_SESSION_FILE
const output = process.env.ERGON_MEASURE_OUTPUT
if (!base || !sessionFile || !output) throw Error('Defina ERGON_MEASURE_URL, ERGON_MEASURE_SESSION_FILE e ERGON_MEASURE_OUTPUT')
const labels = { os:'Ordens de serviço',clientes:'Clientes',solicitacoes:'Solicitações',pecas:'Peças',inicio:'Início',dashboard:'Dashboard' }

;(async () => {
  const session = JSON.parse(fs.readFileSync(sessionFile, 'utf8'))
  const browser = await chromium.launch({headless:true})
  try {
    const context = await browser.newContext({ viewport:{width:1440,height:1000}, locale:'pt-BR' })
    await context.addInitScript(s => sessionStorage.setItem('ergon-admin',JSON.stringify(s)), session)
    const page = await context.newPage(), errors = [], requests = []
    page.on('pageerror', e => errors.push(e.message))
    page.on('request', r => { if(r.url().includes('/api/')) requests.push({path:new URL(r.url()).pathname,method:r.method()}) })
    await page.goto(base)
    await page.locator('main[data-view="inicio"][aria-busy="false"] .home-panels').waitFor({timeout:60000})
    // A fase de preparação é registrada separadamente do tempo de clique.
    const prepareStart = Date.now()
    await page.waitForLoadState('networkidle')
    const preparation_ms = Date.now()-prepareStart
    await page.evaluate(() => {
      window.__navMeasure = { target:null, pending:null, result:null }
      const check = () => {
        const state=window.__navMeasure, main=document.querySelector('main[data-view]')
        if (!state.pending || state.pending.frame || !main || main.dataset.view!==state.target || main.getAttribute('aria-busy')!=='false') return
        state.pending.frame=true
        requestAnimationFrame(() => requestAnimationFrame(() => {
          if (main.dataset.view!==state.target || main.getAttribute('aria-busy')!=='false') { state.pending.frame=false;return }
          state.result={display_ms:performance.now()-state.pending.start}
          state.pending=null
        }))
      }
      document.addEventListener('click', e => {
        if(!e.target.closest('nav[aria-label="Navegação da assistência"] button'))return
        window.__navMeasure.pending={start:performance.now(),frame:false}
        window.__navMeasure.result=null
        queueMicrotask(check)
      },true)
      new MutationObserver(check).observe(document.body,{childList:true,subtree:true,attributes:true,attributeFilter:['data-view','aria-busy']})
    })
    const results=[]
    for(let cycle=0;cycle<5;cycle++) for(const [view,label] of Object.entries(labels)) {
      const button=page.getByRole('navigation',{name:'Navegação da assistência'}).getByRole('button',{name:label,exact:true})
      if(!await button.count())continue
      const before=requests.length, automationStart=Date.now()
      await page.evaluate(v=>{ window.__navMeasure.target=v },view)
      await button.click()
      await page.waitForFunction(()=>window.__navMeasure.result!==null,null,{timeout:60000})
      const timing=await page.evaluate(()=>window.__navMeasure.result)
      const result={cycle,view,display_ms:Math.round(timing.display_ms*10)/10,automation_ms:Date.now()-automationStart,requests:requests.slice(before)}
      results.push(result);console.log(JSON.stringify(result))
    }
    if(errors.length)throw Error(errors.join('\n'))
    const sorted=results.map(r=>r.display_ms).sort((a,b)=>a-b)
    const percentile=p=>sorted[Math.max(0,Math.ceil(sorted.length*p)-1)]
    const report={at:new Date().toISOString(),base,preparation_ms,
      methodology:'Clique real capturado no navegador até dois frames após conteúdo pronto (aria-busy=false). Preparação e rede medidas separadamente; nenhuma gravação em produção.',
      count:sorted.length,median_ms:percentile(.5),p95_ms:percentile(.95),max_ms:sorted.at(-1),under_100_ms:sorted.filter(v=>v<100).length,results}
    fs.writeFileSync(output,JSON.stringify(report,null,2)+'\n')
    console.log(JSON.stringify({median_ms:report.median_ms,p95_ms:report.p95_ms,max_ms:report.max_ms,under_100_ms:report.under_100_ms,count:report.count,preparation_ms}))
  } finally { await browser.close() }
})().catch(e=>{console.error(e);process.exitCode=1})
