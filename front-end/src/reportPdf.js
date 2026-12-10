import { jsPDF } from 'jspdf'
import { autoTable } from 'jspdf-autotable'

const money = value => Number(value || 0).toLocaleString('pt-BR',{style:'currency',currency:'BRL'})
const date = value => value ? String(value).slice(0,10).split('-').reverse().join('/') : '-'
const definitions = {
  os: {title:'Ordens de serviço',wide:true,columns:[['Id','Número'],['IdCliente','Cliente'],['IdResponsavel','Responsável'],['Status','Status'],['DataRecebimento','Recebimento'],['DataPrevista','Previsão'],['DataConclusao','Conclusão'],['ValorPeca','Peças'],['ValorServico','Serviços'],['ValorMaoObra','Mão de obra'],['Total','Total']]},
  solicitacoes: {title:'Solicitações',wide:true,columns:[['Id','Número'],['Assunto','Assunto'],['Descricao','Descrição'],['Status','Status'],['IdAutor','Autor'],['IdDestinatario','Destinatário']]},
  receitas: {title:'Receitas',financial:true,columns:[['Nome','Nome'],['Descricao','Descrição'],['Valor','Valor'],['Data','Data'],['Ativo','Situação']]},
  despesas: {title:'Despesas',financial:true,columns:[['Nome','Nome'],['Descricao','Descrição'],['Valor','Valor'],['Data','Data'],['Ativo','Situação']]},
  fornecedores: {title:'Fornecedores',columns:[['Nome','Nome'],['Email','Email'],['Telefone','Telefone'],['Ativo','Situação']]},
  'administracao-assistencias': {title:'Assistências',wide:true,columns:[['Nome','Assistência'],['Documento','Documento'],['Plano','Plano'],['ValorMensal','Mensalidade'],['Email','Email'],['Telefone','Telefone'],['Ativo','Situação']]},
  'administracao-cobrancas': {title:'Cobranças de assinatura',wide:true,financial:true,columnWidths:[42,20,25,47,12,13,26,30,26,28],columns:[['Assistencia','Assistência'],['Plano','Plano'],['Tipo','Tipo'],['Complemento','Complemento'],['Mes','Mês'],['Ano','Ano'],['Valor','Valor'],['Status','Situação'],['DataVencimento','Vencimento'],['DataPagamento','Pagamento']]},
}

export function createReportPdf(resource, rows, {company='',period='',references={},now=new Date()} = {}) {
  const definition = definitions[resource]
  if (!definition) throw Error('Relatório não disponível')
  const doc = new jsPDF({orientation:definition.wide ? 'landscape':'portrait',unit:'mm',format:'a4',compress:true})
  const width = doc.internal.pageSize.getWidth(), height = doc.internal.pageSize.getHeight(), margin = 14
  const clean = value => String(value ?? '-').replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/g,'')
  const cell = (row,key) => {
    const value = row[key]
    if (key === 'Total') return money(Number(row.ValorMaoObra || 0)+Number(row.ValorPeca || 0)+Number(row.ValorServico || 0))
    if (key.startsWith('Valor')) return money(value)
    if (key.startsWith('Data')) return date(value)
    if (key === 'Ativo') return value ? 'Ativo':'Inativo'
    if (key === 'Status' && resource === 'administracao-cobrancas') return value || (row.Paga ? 'Paga':'Em aberto')
    if (key === 'Paga') return value ? 'Paga':'Em aberto'
    if (key === 'Status' && resource === 'os' && value === 'Concluída') return 'Concluída - aguardando pagamento'
    const source = {IdCliente:'clientes',IdResponsavel:'usuarios',IdAutor:'usuarios',IdDestinatario:'usuarios'}[key]
    if (source) return references[source]?.find(item => String(item.Id) === String(value))?.Nome || (value ? `#${value}`:'Gerentes')
    return clean(value || '-')
  }
  doc.setProperties({title:`Ergon - ${definition.title}`,author:company || 'Ergon',creator:'Ergon'})
  doc.setFont('helvetica','normal'); doc.setFontSize(10)
  const companyLines = doc.splitTextToSize(clean(company || 'Ergon'),width-margin*2)
  const metadataY = 25+companyLines.length*4
  const tableY = metadataY+15
  const issued = now.toLocaleString('pt-BR',{dateStyle:'short',timeStyle:'short'})
  const total = definition.financial ? money(rows.reduce((sum,row) => sum+Math.round(Number(row.Valor || 0)*100),0)/100) : null
  const header = () => {
    doc.setFillColor(18,171,157);doc.rect(0,0,width,3,'F')
    doc.setTextColor(22,38,59);doc.setFont('helvetica','bold');doc.setFontSize(18)
    doc.text(`Ergon - ${definition.title}`,margin,17)
    doc.setFont('helvetica','normal');doc.setFontSize(10)
    doc.text(companyLines,margin,25)
    doc.setFontSize(9);doc.setTextColor(83,103,119)
    doc.text(`Emitido em ${issued}`,margin,metadataY)
    doc.text(`${rows.length} registro(s) autorizado(s)${definition.financial ? ` | Período: ${period.split('-').reverse().join('/')}`:''}${total ? ` | Total: ${total}`:''}`,margin,metadataY+5)
  }
  autoTable(doc,{
    startY:tableY,margin:{top:tableY,right:margin,bottom:18,left:margin},
    head:[definition.columns.map(([,label]) => label)],
    body:rows.map(row => definition.columns.map(([key]) => cell(row,key))),
    columnStyles:definition.columnWidths ? Object.fromEntries(definition.columnWidths.map((cellWidth,index) => [index,{cellWidth}])) : {},
    styles:{font:'helvetica',fontSize:definition.wide ? 8:9,cellPadding:3,overflow:'linebreak',valign:'top',lineColor:[228,235,240],lineWidth:.1},
    headStyles:{fillColor:[16,43,64],textColor:255,fontStyle:'bold'},
    alternateRowStyles:{fillColor:[245,248,250]},
    rowPageBreak:'avoid',willDrawPage:header,
  })
  const pages = doc.getNumberOfPages()
  for (let page=1;page<=pages;page++) {
    doc.setPage(page);doc.setFontSize(8);doc.setFont('helvetica','normal');doc.setTextColor(100,119,132)
    doc.text('Ergon - dados acessíveis ao perfil autenticado',margin,height-9)
    doc.text(`Página ${page} / ${pages}`,width-margin,height-9,{align:'right'})
  }
  return doc
}

export function downloadReportPdf(resource, rows, context) {
  const suffix = definitions[resource]?.financial ? context.period : new Date().toLocaleDateString('en-CA')
  createReportPdf(resource,rows,context).save(`ergon-${resource}-${suffix}.pdf`)
}

export function createProjectionPdf(projection, now = new Date()) {
  const doc = new jsPDF({orientation:'landscape',unit:'mm',format:'a4'})
  const months = ['Jan','Fev','Mar','Abr','Mai','Jun','Jul','Ago','Set','Out','Nov','Dez']
  const title = `Simulação das arrecadações ordinárias de ${months[projection.Mes-1]}/${projection.Ano}`
  doc.setProperties({title,author:'Ergon',creator:'Ergon'})
  const margin = 14, width = doc.internal.pageSize.getWidth(), height = doc.internal.pageSize.getHeight()
  const issued = now.toLocaleDateString('pt-BR',{timeZone:'America/Sao_Paulo'})
  const rows = projection.Cobrancas || []
  autoTable(doc,{
    startY:43, margin:{top:43,left:margin,right:margin,bottom:18},
    head:[['Assistências','Vencimento','Mensalidade']],
    body:rows.map(row=>[row.Assistencia,date(row.DataVencimento),money(row.Valor)]),
    foot:[[{content:`${rows.length} cobrança(s)`,colSpan:2},{content:money(projection.ValorTotal),styles:{halign:'right'}}]],
    showFoot:'lastPage',rowPageBreak:'avoid',
    styles:{font:'helvetica',fontSize:10,cellPadding:4,overflow:'linebreak',lineWidth:0.15,lineColor:[210,216,222]},
    headStyles:{fillColor:[255,255,255],textColor:[55,72,86],fontStyle:'bold'},
    alternateRowStyles:{fillColor:[242,244,248]},
    footStyles:{fillColor:[232,237,241],textColor:[25,42,56],fontStyle:'bold'},
    columnStyles:{0:{cellWidth:165},1:{cellWidth:48},2:{halign:'right'}},
    willDrawPage:()=>{
      doc.setFont('helvetica','bold');doc.setFontSize(15);doc.setTextColor(16,43,64)
      doc.text(title,margin,18)
      doc.setFont('helvetica','normal');doc.setFontSize(10)
      doc.text(`Em ${issued}`,margin,26)
      doc.setFontSize(8);doc.setTextColor(90,106,118)
      doc.text('Simulação: mensalidades emitidas e previstas. Nenhuma cobrança é criada por este relatório.',margin,33)
    },
  })
  for(let page=1;page<=doc.getNumberOfPages();page++) {
    doc.setPage(page);doc.setFontSize(8);doc.setTextColor(90,106,118)
    doc.text('Ergon - Administração',margin,height-8)
    doc.text(`Página ${page} / ${doc.getNumberOfPages()}`,width-margin,height-8,{align:'right'})
  }
  return doc
}

export function downloadProjectionPdf(projection) {
  createProjectionPdf(projection).save(`ergon-simulacao-${projection.Ano}-${String(projection.Mes).padStart(2,'0')}.pdf`)
}
