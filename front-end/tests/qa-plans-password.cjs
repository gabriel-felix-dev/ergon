const {chromium,expect}=require(process.env.PLAYWRIGHT_MODULE || 'C:/Users/Gabriel/AppData/Local/npm-cache/_npx/420ff84f11983ee5/node_modules/@playwright/test')
const fs=require('node:fs'),path=require('node:path')
const base=process.env.ERGON_TEST_URL || 'http://127.0.0.1:5193'
if(!['localhost','127.0.0.1'].includes(new URL(base).hostname))throw Error('Use servidor local')
const output=path.resolve(__dirname,'../../temp/tenant-verification/qa-plans-password')
const OLD='Teste1!a',NEW='Nova2!Aa'
const plans=[{Id:1,Nome:'Básico',Categoria:'Basico',ValorMensal:'300.00',Ativo:true,Descricao:'Até 1 gerente e 5 técnicos.\nSem cadastro de fornecedores, receitas e despesas.\nSem relatórios analíticos.\nSem uso de IA.'},{Id:2,Nome:'Premium',Categoria:'Premium',ValorMensal:'500.00',Ativo:true,Descricao:'Funcionários sem limite.\nFornecedores, receitas e despesas.\nRelatórios analíticos e assistente de IA.'}]
;(async()=>{
 fs.mkdirSync(output,{recursive:true});const errors=[];let checks=0
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe'})
 try{
  for(const width of [1440,390,320])for(const role of ['Master','Comum','Gerente','Tecnico','Cliente']){
   const admin=['Master','Comum'].includes(role),manager=role==='Gerente'
   const page=await browser.newPage({viewport:{width,height:1000},locale:'pt-BR'})
   page.on('pageerror',e=>errors.push(e.message));await page.clock.setFixedTime(new Date('2026-12-09T12:00:00-03:00'))
   const rows=plans.map(p=>({...p})),requests=[]
   const company={Id:1,Nome:'Aurora Assistência Técnica',Documento:'73000000000100',Email:'contato@aurora.example',Telefone:'19988887777',Logradouro:'Rua das Flores',Numero:'12',Complemento:'Sala 2',Bairro:'Centro',Cep:'13000000',Cidade:'Campinas',Estado:'SP',PlanoContratado:rows[1]}
   await page.addInitScript(s=>sessionStorage.setItem('ergon-admin',JSON.stringify(s)),{token:'qa-new',usuario:{id:1,kind:admin?'admin':'tenant',nome:'João Pedro Oliveira Nogueira',tipo:role,master:role==='Master'||manager,categoria:'Premium',assistenciaId:1,assistencia:company.Nome}})
   await page.route('**/api/**',async route=>{
    const url=new URL(route.request().url()),endpoint=url.pathname.replace(/^\/api/,''),method=route.request().method();requests.push({method,endpoint,data:route.request().postDataJSON()})
    let json=[],status=200
    if(method==='PUT'&&endpoint==='/auth/senha'){
     const data=route.request().postDataJSON();expect(data.novaSenha).toBe(NEW);expect(data.confirmacaoSenha).toBe(NEW)
     if(data.senhaAtual!==OLD){status=403;json={erro:'Senha atual incorreta'}}else json={mensagem:'Senha alterada. Entre novamente com a nova senha.'}
    }else if(method==='PUT'&&endpoint==='/planos/2'){
     expect(role).toBe('Master');const data=route.request().postDataJSON();rows[1].Descricao=data.descricao;json=rows[1]
    }else{
     expect(method).toBe('GET')
     if(endpoint==='/resumo')json={assistencias:{Ativas:2},periodo:null}
     else if(endpoint==='/planos')json=rows
     else if(endpoint==='/cobrancas')json=[]
     else if(endpoint==='/cobrancas/periodo')json={Mes:12,Ano:2026,Total:0,Excluido:false}
     else if(endpoint==='/cobrancas/projecao')json={Mes:12,Ano:2026,DataVencimento:'2026-12-15',Emitidas:0,Novas:61,Total:61,ValorAGerar:'30500.00',ValorEmitido:'0',ValorTotal:'30500.00',Cobrancas:Array.from({length:61},(_,i)=>({Assistencia:'Assistência '+String(i+1).padStart(2,'0'),Plano:'Premium',Valor:'500',DataVencimento:'2026-12-15',Emitida:false}))}
     else if(endpoint==='/operacao/assistencia')json=company
     else if(endpoint==='/operacao/mensalidades')json=[{Id:1,Plano:'Premium',Tipo:'Mensalidade',Mes:12,Ano:2026,Complemento:'Mensalidade - dezembro/2026',Valor:'500',Paga:false,DataVencimento:'2026-12-15'}]
     else if(endpoint==='/operacao/resumo')json={osAbertas:0,porResponsavel:[],solicitacoesRecentes:[],aguardandoResposta:0}
     else if(endpoint==='/operacao/opcoes')json={clientes:[],usuarios:[],pecas:[],servicos:[]}
     else if(endpoint.startsWith('/operacao/'))json={itens:[],total:0}
    }
    await route.fulfill({status,json})
   })
   await page.goto(base)
   const menu=async label=>{await page.getByLabel('Abrir menu do usuário').click();await page.getByRole('button',{name:label,exact:true}).click()}
   if(role==='Master'){
    await menu('Planos')
    await page.getByRole('row').filter({hasText:'Premium'}).getByRole('button',{name:'Editar',exact:true}).click()
    const dialog=page.getByRole('dialog')
    await expect(dialog.getByLabel('Descrição do plano',{exact:true})).toHaveValue(plans[1].Descricao)
    const description='Funcionários sem limite.\nRelatórios analíticos.\nSuporte e assistente de IA.'
    await dialog.getByLabel('Descrição do plano',{exact:true}).fill(description)
    await page.screenshot({path:path.join(output,`plano-descricao-${width}.png`),fullPage:true})
    await dialog.getByRole('button',{name:'Salvar plano',exact:true}).click();await expect(dialog).not.toBeVisible()
    await expect(page.getByText(description,{exact:true})).toBeVisible()
    await page.getByRole('row').filter({hasText:'Premium'}).getByRole('button',{name:'Editar',exact:true}).click()
    await expect(dialog.getByLabel('Descrição do plano',{exact:true})).toHaveValue(description)
    await dialog.getByRole('button',{name:'Cancelar',exact:true}).click();checks+=4
   }
   if(admin){
    await page.getByRole('navigation').getByRole('button',{name:'Cobranças',exact:true}).click()
    await page.getByRole('button',{name:'Gerar cobranças',exact:true}).click()
    const dialog=page.getByRole('dialog',{name:'Revisar geração de cobranças',exact:true})
    await expect(dialog.locator('tbody tr')).toHaveCount(25)
    await expect(dialog.getByText('Exibindo 25 de 61 assistências',{exact:true})).toBeVisible()
    await dialog.getByRole('button',{name:'Carregar mais 25',exact:true}).click();await expect(dialog.locator('tbody tr')).toHaveCount(50)
    await expect(dialog.getByRole('button',{name:'Confirmar geração',exact:true})).toBeEnabled()
    await dialog.getByRole('button',{name:'Carregar todas',exact:true}).click();await expect(dialog.locator('tbody tr')).toHaveCount(61)
    await expect(dialog.getByRole('button',{name:'Carregar todas',exact:true})).toHaveCount(0)
    await dialog.getByRole('button',{name:'Cancelar',exact:true}).click()
    await page.getByRole('button',{name:'Gerar cobranças',exact:true}).click();await expect(dialog.locator('tbody tr')).toHaveCount(25)
    await dialog.getByRole('button',{name:'Carregar mais 25',exact:true}).click()
    await dialog.getByRole('button',{name:'Carregar mais 25',exact:true}).click();await expect(dialog.locator('tbody tr')).toHaveCount(61)
    await dialog.getByRole('button',{name:'Cancelar',exact:true}).click()
    await page.getByRole('button',{name:'Gerar cobranças',exact:true}).click();await expect(dialog.locator('tbody tr')).toHaveCount(25)
    await page.screenshot({path:path.join(output,`cobrancas-25-${role}-${width}.png`),fullPage:true})
    await dialog.getByRole('button',{name:'Cancelar',exact:true}).click()
    expect(requests.filter(r=>r.method==='POST')).toHaveLength(0);checks+=9
   }
   if(manager){
    await menu('Minha assistência')
    const panel=page.getByRole('region',{name:'Plano contratado',exact:true})
    await expect(panel.getByText('Premium',{exact:true})).toBeVisible()
    await expect(panel.getByText(plans[1].Descricao,{exact:true})).toBeVisible()
    const formCard=page.getByRole('heading',{name:'Dados cadastrais',exact:true}).locator('..')
    const first=await formCard.boundingBox(),second=await panel.boundingBox()
    if(width===1440)expect(second.x).toBeGreaterThan(first.x+first.width-1)
    else expect(second.y).toBeGreaterThan(first.y)
    await page.screenshot({path:path.join(output,`minha-assistencia-${width}.png`),fullPage:true})
    await menu('Financeiro')
    const cell=page.getByRole('cell',{name:'Premium',exact:true})
    await expect(cell).toBeVisible();await expect(cell.locator('small')).toHaveCount(0)
    await page.screenshot({path:path.join(output,`financeiro-plano-${width}.png`),fullPage:true});checks+=5
   }
   // The same screen is available to every account type.
   await menu('Alterar senha')
   await expect(page.getByLabel('Senha atual',{exact:true})).toHaveAttribute('type','password')
   await page.getByLabel('Senha atual',{exact:true}).fill(OLD)
   await page.getByLabel('Nova senha',{exact:true}).fill(NEW)
   await page.getByRole('button',{name:'Cancelar',exact:true}).click()
   await menu('Alterar senha')
   await expect(page.getByLabel('Senha atual',{exact:true})).toHaveValue('')
   await expect(page.getByLabel('Nova senha',{exact:true})).toHaveValue('')
   await page.getByLabel('Senha atual',{exact:true}).fill('Errada1!')
   await page.getByLabel('Nova senha',{exact:true}).fill(NEW)
   await page.getByLabel('Confirme a nova senha',{exact:true}).fill('Outra2!A')
   await page.getByRole('button',{name:'Salvar nova senha',exact:true}).click()
   await expect(page.getByRole('alert')).toContainText('não conferem')
   expect(requests.filter(r=>r.endpoint==='/auth/senha')).toHaveLength(0)
   await page.getByLabel('Confirme a nova senha',{exact:true}).fill(NEW)
   await page.getByRole('button',{name:'Salvar nova senha',exact:true}).click()
   await expect(page.getByRole('alert')).toContainText('Senha atual incorreta')
   await page.getByLabel('Senha atual',{exact:true}).fill(OLD)
   await page.screenshot({path:path.join(output,`senha-${role}-${width}.png`),fullPage:true})
   expect(await page.evaluate(()=>JSON.stringify(sessionStorage).includes('Nova2!Aa'))).toBe(false)
   expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy()
   await page.getByRole('button',{name:'Salvar nova senha',exact:true}).click()
   await expect(page.getByRole('heading',{name:'Acesse sua conta',exact:true})).toBeVisible()
   await expect(page.getByRole('status')).toContainText('Senha alterada')
   expect(await page.evaluate(()=>sessionStorage.getItem('ergon-admin'))).toBe(null);checks+=10
   await page.close()
  }
  expect(errors).toEqual([])
  const report={resultado:'aprovado',verificacoes:checks,perfis:['Master','Comum','Gerente','Tecnico','Cliente'],larguras:[1440,390,320],descricao_planos:true,painel_plano_contratado:true,carregamento_25_50_todas:true,troca_senha:true,senha_atual_obrigatoria:true,sessao_encerrada_apos_troca:true,coluna_plano_limpa:true}
  fs.writeFileSync(path.join(output,'resultado.json'),JSON.stringify(report,null,2));console.log(JSON.stringify(report))
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
