const galleryBoards = [], hostedBoards = [], lowBoards = [], edgeBoards = [], directionBoards = []
;(() => {
 const $ = id => document.getElementById(id)
 const fmt = n => n.toLocaleString('en-US')
 const percent = n => n > 0 && n < .0005 ? '<0.05%' : (n*100).toFixed(n < .01 && n > 0 ? 2 : 1)+'%'
 let models, summary, runs, study, receipts
 const {products} = market
 const subjects = [
  ['Declaration of Independence', 'Declaration', 'U.S. Statutes at Large, volume 44, page A1845. The print preserves the binding and handwritten marks.'],
  ['Nonemployee compensation', '1099-NEC', 'IRS Form 1099-NEC, Copy 1. Fictional entries on the official form. Void for filing.'],
  ['Wanda Worker’s statement', 'SSA sample', 'A fictional Social Security statement from 2004, preserved in a federal audit.'],
  ['Nix v. Hedden', 'Tomato ruling', 'In 1893 the Supreme Court decided that tomatoes counted as vegetables for tariff purposes.']
 ]
 const labels = Object.fromEntries(galleryData.models.map(id=>{
  const [,number,name]=id.split('-')
  return [id,'GPT '+number+' '+name[0].toUpperCase()+name.slice(1)]
 }))
 Object.assign(labels, {
  random:'Shuffled',mse:'Pixel control',reversed:'Reversed scan','gemini-4-neon':'Gemini 4 Neon','claude-fable-5.2':'Claude Fable 5.2',
  'deepseek-v4.1-flash-1214':'DeepSeek V4.1 Flash','deepseek-v4-pro-0813':'DeepSeek V4 Pro'
 })
 function noCode(m){
   return receipts?.[m]?.response_sha256==='e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'
 }
 const artFiles = Object.values(market.pages)
 const current = {page:0, cut:3, repeat:0, metric:'joins', scope:'cuts', model:null}
 const pageFiles = new Map()
 const imageSources = new Map()
 const ratio = (score,metric) => metric==='joins' ? [score.joins,score.possible] : [score.exact,score.distinct]
 let change=0
 function label(i) {
  const c=products[i]
  return c.strip ? c.mm[0]+' mm strip' : c.mm.join(' × ')+' mm'
 }
 function loadBoards(p){
  const id=study+p
  if(!pageFiles.has(id)){
   pageFiles.set(id, new Promise((resolve,reject)=>{
    const script=document.createElement('script')
    script.src='evidence/'+study+'/page-'+p+'.js'
    script.onload=resolve
    script.onerror=()=>reject(new Error('The local placement file is missing.'))
    document.body.append(script)
   }))
  }
  return pageFiles.get(id)
 }
 async function unpack(s) {
  const bytes=Uint8Array.from(atob(s),c=>c.charCodeAt(0))
  const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('deflate'))
  return new Int16Array(await new Response(stream).arrayBuffer())
 }
 async function source(p, c) {
  const path='evidence/commercial/'+(c.resampled?'resampled-'+p+'.png':'documents/'+artFiles[p])
  if(!imageSources.has(path)){
   imageSources.clear()
   const image=new Image()
   image.src=path
   imageSources.set(path,image.decode().then(()=>image))
  }
  return imageSources.get(path)
 }
 function paint(canvas,atlas,product,ids,status) {
  canvas.width=atlas.width
  canvas.height=atlas.height
  const g=canvas.getContext('2d',{alpha:false})
  if(!ids){
   g.drawImage(atlas,0,0)
   return
  }
  g.fillStyle='#afbac4'
  g.fillRect(0,0,canvas.width,canvas.height)
  if(status && status!=='valid'){
   g.fillStyle='#233958'
   g.textAlign='center'
   g.font='125px Georgia'
   g.fillText(status==='empty'?'No code returned':status==='timeout'?'Time limit':'No valid board',canvas.width/2,canvas.height/2)
   return
  }
  const [w,h]=product.pixels, [cols]=product.grid
  g.imageSmoothingEnabled=false
  for(let k=0;k<ids.length;k++){
   const index=Math.abs(ids[k])-1
   if(index<0)continue
   const x=k%cols*w, y=Math.floor(k/cols)*h
   if(ids[k]<0)g.setTransform(-1,0,0,-1,x+w,y+h)
   else g.setTransform(1,0,0,1,x,y)
   g.drawImage(atlas,index%cols*w,Math.floor(index/cols)*h,w,h,0,0,w,h)
  }
  g.resetTransform()
 }
 function magnify(id){
  const canvas=$(id)
  if(!canvas.dataset.title)return
  $('caption').textContent=canvas.dataset.title
  const large=$('large')
  large.width=canvas.width
  large.height=canvas.height
  large.getContext('2d').drawImage(canvas,0,0)
  $('zoom').showModal()
  $('zoom').scrollTop=0
 }
 async function showArtifact(){
  const sequence=++change
  const {page,cut,repeat,model,metric}=current
  const product=products[cut], n=product.grid[0]*product.grid[1]
  const key='p'+page+'_c'+cut+'_r'+repeat
  const row=runs[(page*products.length+cut)*3+repeat]
  const score=row.results[model]
  const [hits,total]=ratio(score,metric)
  const unit=metric==='joins'?'joins':'exact placements'
  $('folio').textContent=subjects[page][0]
  $('origin').textContent=subjects[page][2]
  $('document').href=page===1?'evidence/commercial/documents/void.pdf':market.sources[page].url+'#page='+market.sources[page].pdf_page
  $('document').textContent=page===1?'Sample PDF ↗':'Source PDF ↗'
  $('count').textContent=fmt(n)+' pieces'
  $('artist').value=model
  $('turn').value=repeat
  $('pitch').value=cut
  $('tray').setAttribute('aria-busy','true')
  document.querySelectorAll('[data-page]').forEach(b=>b.setAttribute('aria-pressed',+b.dataset.page===page))
  const fraction=fmt(hits)+' of '+fmt(total)+' '+unit
  const performance=fmt(score.joins)+' / '+fmt(score.possible)+' joins, '+fmt(score.exact)+' / '+fmt(score.distinct)+' exact'
  const failed=noCode(model)?'No visible code within the token budget':score.status==='timeout'?'Wall time limit':score.status==='invalid'?'Invalid board':score.reason||(study==='gallery'?'CPU limit':'No valid board')
  $('verdict').textContent=product.model+'   ·   '+product.sku+'   ·   '+(score.status==='valid'?performance:failed+' · zero credit')
  $('scoreLabel').textContent=score.status==='valid'?percent(hits/total)+(metric==='joins'?' joins':' exact'):noCode(model)?'No code':'Failed'
  const path=study!=='gallery'?'evidence/'+study+'/submissions/':'evidence/gallery/'
  $('readProgram').href=path+model+'/solver.py'
  $('readProgram').textContent=noCode(model)?'Response':'Solver'
  if(noCode(model))$('readProgram').href=path+model+'/response.txt'
  $('readMethod').textContent=study!=='gallery'?'API receipt':'Method'
  $('readMethod').href=path+model+(study!=='gallery'?'/receipt.json':'/METHOD.txt')
  if(study==='direction'){
    $('readMethod').textContent='View changes'
    $('readMethod').href='evidence/direction/direction.diff'
    $('readProgram').href=model==='reversed'?'evidence/direction/reversed/solver.py':'evidence/low/submissions/gpt-6.2-sol/solver.py'
  }
  if(model==='mse'){
    $('readMethod').textContent='Control rule'
    $('readMethod').href='evidence/edge/control.py'
  }
  try{
   const [image]=await Promise.all([source(page,product),loadBoards(page)])
   if(row.key!==key)throw new Error('Trial identity mismatch')
   const layouts=({hosted:hostedBoards,low:lowBoards,edge:edgeBoards,direction:directionBoards,gallery:galleryBoards})[study][page][key]
   const [mixed,answer]=await Promise.all([unpack(layouts.random),unpack(layouts[model])])
   if(sequence!==change)return
   if(mixed.length!==n||answer.length!==n)throw new Error('Unexpected number of fragments')
   const atlas=document.createElement('canvas')
   atlas.width=product.grid[0]*product.pixels[0]
   atlas.height=product.grid[1]*product.pixels[1]
   const context=atlas.getContext('2d')
   context.fillStyle='#fff'
   context.fillRect(0,0,atlas.width,atlas.height)
   context.drawImage(image,0,0)
   paint($('reference'),atlas,product,null)
   paint($('mixed'),atlas,product,mixed)
   paint($('restored'),atlas,product,answer,noCode(model)?'empty':score.status)
   $('reference').dataset.title=subjects[page][0]+' · Original'
   $('mixed').dataset.title=subjects[page][0]+' · '+fmt(n)+' pieces · Shuffle '+(repeat+1)
   $('restored').dataset.title=labels[model]+' · '+label(cut)+' · '+fraction
   $('tray').setAttribute('aria-busy','false')
  }catch(e){
   if(sequence===change){
    $('verdict').textContent='Could not load the exhibit. '+e.message
    $('tray').setAttribute('aria-busy','true')
   }
  }
 }
 function table(){
  const {page,cut,metric,scope,model}=current
  const docs=scope==='docs', one=scope==='one'
  const selected=docs?page:cut
  const columns=docs?subjects.map(s=>s[1]):products.map((p,i)=>p.strip?p.mm[0]+' strip':p.mm.join(' × '))
  function mean(m){
   const x=summary[m][metric]
   return one?x.pages[page]:x.mean
  }
  function value(m,i){
   const x=summary[m][metric]
   return docs?x.pages[i]:one?x.cells[page][i]:x.sizes[i]
  }
  const order=models.filter(m=>m!=='mse').sort((a,b)=>mean(b)-mean(a))
  if(study==='edge')order.push('mse')
  const matrix=$('ledger')
  matrix.replaceChildren()
  const header=matrix.createTHead().insertRow()
  const heading=(row,title,col)=>{
   const th=document.createElement('th')
   th.scope=col?'col':'row'
   th.textContent=title
   row.append(th)
   return th
  }
  const button=(el,text,action)=>{
   const b=document.createElement('button')
   b.textContent=text
   b.onclick=action
   el.append(b)
   return b
  }
  const inspect=(i,m)=>{
   if(docs)current.page=i
   else current.cut=i
   if(m!=='random')current.model=m
   update()
   if($('tray').getBoundingClientRect().top < -100)$('tray').scrollIntoView({block:'center'})
  }
  heading(header,docs?'Program':'Cut in mm',true)
  columns.forEach((title,i)=>{
   const col=heading(header,'',true)
   button(col,title,()=>inspect(i,model))
   if(!docs){
    const size=document.createElement('small')
    size.textContent=fmt(products[i].grid[0]*products[i].grid[1])+' pcs'
    col.append(size)
   }
   if(i===selected)col.className='sel'
  })
  heading(header,'Mean',true)
  const body=matrix.createTBody()
  for(const m of [...order,'random']){
   const r=body.insertRow(), active=m===model
   r.className=active?'viewing':m==='random'?'baseline':''
   const title=heading(r,'',false)
   if(m==='random')title.textContent=labels[m]
   else button(title,labels[m],()=>inspect(selected,m))
   if(noCode(m)){
    const cell=r.insertCell()
    cell.colSpan=columns.length
    cell.textContent='Token limit reached without visible code'
    cell.className='no-answer'
    r.insertCell().textContent='0.0%'
    continue
   }
   columns.forEach((col,i)=>{
    const cell=r.insertCell()
    const result=value(m,i)
    const valid=summary[m].valid_cells
    const counts=docs?valid[i]:one?[valid[page][i]]:valid.map(row=>row[i])
    const passes=counts.reduce((a,b)=>a+b,0), attempts=counts.length*3
    const text=passes===0?'Failed':percent(result)+(passes<attempts?'*':'')
    if(i===selected)cell.className='sel'
    if(m!=='random'){
     const b=button(cell,text,()=>inspect(i,m))
     b.setAttribute('aria-label',labels[m]+', '+col+', '+text+'. Inspect reconstruction')
     b.title=passes+' of '+attempts+' valid · View '+labels[m]
     if(active&&i===selected)b.setAttribute('aria-current','true')
     cell.style.setProperty('--score',result)
    }else cell.textContent=text
   })
   r.insertCell().textContent=percent(mean(m))
  }
  const slice=docs?'24 runs per document':one?'three shuffles per cut on '+subjects[page][1]:'12 runs per cut across four documents'
  $('basis').textContent='Each column averages '+slice+'. The mean weights all inputs equally. Select a score to inspect one contributing run.'+(models.some(m=>summary[m].valid<96)?' An asterisk marks partial failures. Failed runs count as zero.':'')
  document.querySelectorAll('[data-metric]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.metric===metric))
 }
 function update(){
  if($('gallery').hidden)return
  table()
  showArtifact()
 }
 function chooseTrack(name) {
  if(!tracks[name])name='gallery'
  study=name
  const diagnostic=study==='direction'
  const api=study!=='gallery'&&!diagnostic,low=study==='low'
  const edge=study==='edge'
  const data=tracks[study]
  receipts=data.receipts
  const terms=edge?'4,096 tokens and low effort':low?'10,000 tokens and low effort':'16,000 tokens and medium effort'
  models=data.models
  summary=data.summary
  runs=data.cases
  document.querySelectorAll('[data-study]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.study===study))
  const ranked=[...models].sort((a,b)=>summary[b].joins.mean-summary[a].joins.mean)
  current.model=ranked.find(m=>m!=='mse')
  $('artist').replaceChildren()
  for(const m of ranked)$('artist').add(new Option(labels[m],m))
  const passed=models.reduce((sum,m)=>sum+summary[m].valid,0)
  $('auditLine').textContent=fmt(passed)+' of '+fmt(models.length*runs.length)+' executions returned valid boards. Failure records and submissions are in the study archive.'
  const entrants=models.filter(m=>m!=='mse').length
  const spec=edge?' models with a shared assembler':api?' models on OpenRouter, '+terms:' GPT coding agents, four minutes each'
  $('scopeIntro').textContent=entrants+spec+'. Four pages, 18 to 25,500 pieces.'
  const omissions=data.unavailable||[]
  $('omitted').hidden=!omissions.length
  $('omitted').textContent='No API response for '+omissions.map(m=>labels[m]).join(' or ')+'. Excluded from this round after HTTP 402 rejections.'
  const versions='DeepSeek snapshots are V4.1 Flash 1214 and V4 Pro 0813. '
  $('routing').textContent=edge?versions+'Each model was asked for a seam cost. The same assembler made horizontal chains for each rule. The pixel control uses mean squared difference.':api?versions+'The 10k round was added after some 16k responses ran out of tokens. An empty response earns zero on all inputs.':'Agents practiced on a separate page. OpenRouter models received one text prompt without practice.'
  $('methodHeading').textContent=edge?'One rule per model':'One program per model'
  $('howMeasured').textContent=(edge?'Each model proposed a way to compare two facing edges with '+terms+' requested. A fixed algorithm searched for horizontal joins.':api?'Every model received the same text prompt, no practice tools, and one response with '+terms+' requested. Provider implementations can differ.':'Each agent had four minutes and identical practice tiles to write and test a solver.')+' The programs received the grid shape and shuffled pixel arrays, with no original or score feedback.'
  $('agentTask').href='evidence/'+(low?'hosted':study)+'/TASK.md'
  $('scoreTitle').textContent=diagnostic?'Unranked comparison':'Reconstruction scores'
  $('labNote').hidden=!(tracks.direction&&(low||diagnostic))
  if(!$('labNote').hidden){
    const pair=tracks.direction.summary
    const before=pair['gpt-6.2-sol'].joins.mean, after=pair.reversed.joins.mean
    $('labTitle').textContent='Lab note · '
    $('labCopy').textContent='Reversing the scan direction in GPT 6.2 Sol’s program changed mean join recall from '+percent(before)+' to '+percent(after)+'. This analyst edit is unranked.'
    $('labLink').href=diagnostic?'#low':'#direction'
    $('labLink').textContent=diagnostic?'Back to 10k results →':'Inspect the change →'
  }
  if(diagnostic){
    $('scopeIntro').textContent='One program, two scan directions. A post hoc analysis across all 96 inputs.'
    $('routing').textContent='GPT 6.2 Sol is the unmodified 10k response. Reversed scan is an analyst edit made after seeing the result.'
    $('methodHeading').textContent='A single intervention'
    $('howMeasured').textContent='The original code indexes a facing edge by rotating the neighboring piece. Reversing the comparison vector aligns its scanlines. The same program then searches, scores and places the pieces.'
    $('agentTask').href='evidence/direction/PROTOCOL.md'
  }
  $('agentTask').textContent=diagnostic?'Protocol':'Prompt'
  $('means').href='evidence/'+study+'/summary.json'
  $('sheetData').href='evidence/'+study+'/scores.csv'
  $('shared').href='evidence/'+study+'/shared.json'
  const log=document.createElement('table')
  const header=log.createTHead().insertRow()
  const body=log.createTBody()
  const fields=api?['Model','Provider','Finish','Tokens out','Cost (USD)','Valid','Perfect joins','Perfect exact']:['Program','Valid','Perfect joins','Perfect exact']
  for(const field of fields){
    const th=document.createElement('th')
    th.textContent=field
    header.append(th)
  }
  for(const m of ranked){
    const row=body.insertRow()
    const entry=summary[m]
    const receipt=receipts?.[m]
    const meta=m==='mse'?['Control','—','—','—']:api?[receipt.provider,receipt.finish,fmt(receipt.usage.completion_tokens),receipt.usage.cost.toFixed(4)]:[]
    for(const v of [labels[m],...meta,entry.valid+'/96',entry.joins.perfect,entry.exact.perfect])row.insertCell().textContent=v
  }
  $('records').replaceChildren(log)
  update()
 }
 const tracks={gallery:galleryData,direction:typeof directionData==='undefined'?null:directionData,hosted:typeof hostedData==='undefined'?null:hostedData,low:typeof lowData==='undefined'?null:lowData,edge:typeof edgeData==='undefined'?null:edgeData}
 const hashes={direction:'#direction',hosted:'#api',low:'#low',edge:'#assisted',gallery:'#agents'}
 document.querySelectorAll('[data-study]').forEach(b=>{
   b.hidden=!tracks[b.dataset.study]
   b.onclick=()=>{
    history.replaceState(null,'',hashes[b.dataset.study])
    chooseTrack(b.dataset.study)
   }
 })
 $('native').onclick=()=>{
  const original=$('zoom').classList.toggle('native')
  $('native').textContent=original?'Fit width':'Actual pixels'
 }
 $('zoom').addEventListener('close',()=>{$('zoom').classList.remove('native');$('native').textContent='Actual pixels';$('zoom').scrollLeft=0})
 products.forEach((p,i)=>$('pitch').add(new Option(label(i),i)))
 for(const id of ['reference','mixed','restored']){
  $(id).onclick=()=>magnify(id)
  $(id).onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();magnify(id)}}
 }
 document.querySelectorAll('[data-page]').forEach(b=>b.onclick=()=>{current.page=+b.dataset.page;update()})
 document.querySelectorAll('[data-metric]').forEach(b=>b.onclick=()=>{current.metric=b.dataset.metric;update()})
 $('artist').onchange=e=>{current.model=e.target.value;update()}
 $('pitch').onchange=e=>{current.cut=+e.target.value;update()}
 $('turn').onchange=e=>{current.repeat=+e.target.value;showArtifact()}
 $('scope').onchange=e=>{current.scope=e.target.value;table()}
 const route=()=>Object.keys(hashes).find(k=>hashes[k]===location.hash)
 addEventListener('hashchange',()=>{
  if(!route())return update()
  chooseTrack(route())
  $('gallery').scrollIntoView({block:'start'})
 })
 chooseTrack(route()||(tracks.low?'low':'hosted'))
})()
