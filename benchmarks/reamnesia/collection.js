const placements = []

;(() => {
  const $ = id => document.getElementById(id)
  const { papers, cuts, models, summary } = study
  const entries = Object.keys(models)
  const controls = entries.filter(m => models[m].control)
  const participants = entries.filter(m => !models[m].control)
  const fmt = n => n.toLocaleString('en-US')
  const pct = x => x > 0 && x < 0.00005 ? '<0.01%' : (x * 100).toFixed(2) + '%'
  const size = cut => cut.pitch ? cut.width + ' × ' + cut.pitch + ' mm' : cut.width + ' mm strip'
  const count = cut => cut.grid[0] * cut.grid[1]
  const state = { page: 0, cut: 3, model: null, mode: 'shreds' }
  const pages = new Map()
  const stage = document.querySelector('.stage')
  const compactTable = matchMedia('(max-width: 740px)')
  const groups = {
    strips: cut => cut.pitch === null,
    crosscuts: cut => cut.pitch !== null,
    p7: cut => cut.level === 7
  }
  let firstCut = 0
  let currentSheet = null
  let revision = 0

  function button(parent, text, action) {
    const control = document.createElement('button')
    control.textContent = text
    control.onclick = action
    parent.append(control)
    return control
  }

  function header(row, text) {
    const cell = document.createElement('th')
    cell.scope = row.parentElement.tagName === 'THEAD' ? 'col' : 'row'
    cell.textContent = text
    row.append(cell)
    return cell
  }

  const marks = {
    anthropic: 'claude-color', openai: 'openai', google: 'gemini-color', deepseek: 'deepseek-color'
  }
  function mark(model) {
    if (model.control) return null
    return 'icons/' + marks[model.family] + '.svg'
  }

  function addMark(parent, model) {
    if (model.control) return
    const icon = new Image(17, 17)
    icon.alt = ''
    icon.src = mark(model)
    parent.prepend(icon)
  }

  function addBaselineLink(cell) {
    const link = document.createElement('a')
    link.className = 'baseline-link'
    link.href = 'https://github.com/Lazarus-931/OPSEC-Bench/blob/3e612e77fc026b3624284938bd80a345f5e40ff6/benchmarks/reamnesia/evidence/edge/control.py'
    link.target = '_blank'
    link.rel = 'noopener noreferrer'
    link.textContent = '[baseline]'
    link.title = 'How Pixel difference works and where to find the code'
    link.setAttribute('aria-haspopup', 'dialog')
    cell.append(' ', link)
  }

  function averages(model, page, cut, group) {
    const values = summary[model].cells.filter((_, i) =>
      (page === null || Math.floor(i / cuts.length) === page) &&
      (cut === null || i % cuts.length === cut) &&
      (!group || group(cuts[i % cuts.length])))
    const sum = field => values.reduce((n, x) => n + x[field], 0)
    return { joins: sum('joins') / values.length, exact: sum('exact') / values.length }
  }

  function ranking(page, cut, metric = 'joins', group) {
    const results = Object.fromEntries(entries.map(m => [m, averages(m, page, cut, group)]))
    const ordered = [...participants].sort((a, b) => results[b][metric] - results[a][metric])
    return { results, ordered }
  }

  function leaderboard() {
    const scope = $('scope').value
    const page = ['page', 'cell'].includes(scope) ? state.page : null
    const cut = ['cut', 'cell'].includes(scope) ? state.cut : null
    const { results, ordered } = ranking(page, cut, 'joins', groups[scope])
    const delta = 100 * (results[state.model].joins - results.mse.joins)
    const margin = Math.abs(delta).toFixed(2)
    const name = models[state.model].name
    const direction = delta > 0 ? 'above' : 'below'
    $('difference').textContent = state.model === 'mse' ? 'The control uses the same assembler with a fixed pixel rule.'
      : models[state.model].empty ? 'The model returned no code, so all its trials scored zero.'
      : Math.abs(delta) < .005 ? name + ' is within 0.005 percentage points of the pixel baseline on joins.'
      : name + ' is ' + margin + ' percentage points ' + direction + ' the pixel baseline on joins.'
    const [list, base] = $('scores').tBodies
    const focused = $('scores').contains(document.activeElement) && document.activeElement.dataset.model
    list.replaceChildren()
    base.replaceChildren()
    let previous = null
    let rank = 0
    for (const [i, id] of [...ordered, ...controls].entries()) {
      const model = models[id], value = results[id]
      const row = (model.control ? base : list).insertRow()
      if (Math.abs(previous - value.joins) > 1e-12 || previous === null) rank = i + 1
      previous = value.joins
      row.insertCell().textContent = model.control || model.empty ? '–' : rank
      const title = header(row, model.name)
      if (id !== 'random') {
        title.replaceChildren()
        const select = () => chooseModel(id)
        const b = button(title, model.name, select)
        b.dataset.model = id
        addMark(b, model)
        if (id === 'mse') addBaselineLink(title)
        b.setAttribute('aria-pressed', state.model === id)
        row.classList.toggle('selected', state.model === id)
        row.onclick = event => { if (!event.target.closest('button, a')) select() }
      } else {
        row.className = 'static'
      }
      if (model.empty) row.classList.add('muted')
      const recall = row.insertCell()
      recall.textContent = model.empty ? 'No code' : pct(value.joins)
      recall.title = (value.joins * 100).toFixed(5) + '%'
      row.insertCell().textContent = model.empty ? '—' : pct(value.exact)
    }
    if (focused) $('scores').querySelector('[data-model="' + focused + '"]')?.focus({preventScroll: true})
  }

  function showCuts(start) {
    firstCut = Math.max(0, Math.min(cuts.length - 2, start))
    $('backCuts').disabled = firstCut === 0
    $('moreCuts').disabled = firstCut + 2 >= cuts.length
    $('range').textContent = (firstCut + 1) + '–' + (firstCut + 2) + ' of ' + cuts.length
    for (const row of $('matrix').rows) {
      for (let i = 1; i < row.cells.length; i++) {
        const cell = row.cells[i]
        if (cell.colSpan > 1) cell.colSpan = compactTable.matches ? 2 : cuts.length
        else cell.hidden = compactTable.matches && (i <= firstCut || i > firstCut + 2)
      }
    }
  }

  function matrix() {
    const table = $('matrix')
    table.replaceChildren()
    const metric = $('metric').value
    const page = $('slice').value === 'all' ? null : Number($('slice').value)
    const { ordered } = ranking(page, null, metric)
    $('matrixNote').textContent = (page === null ? '30' : '3') + ' trials per score. Select a result to see the first shuffle.'
    const row = table.createTHead().insertRow()
    header(row, 'Cut in mm')
    for (const cut of cuts) {
      const title = header(row, size(cut).replace(' mm', ''))
      const level = document.createElement('span')
      level.textContent = 'P-' + cut.level
      title.prepend(level)
    }
    const body = table.createTBody()
    for (const id of [...ordered, ...controls]) {
      const r = body.insertRow()
      const title = header(r, models[id].name)
      addMark(title, models[id])
      if (id === 'mse') addBaselineLink(title)
      if (models[id].empty) {
        const cell = r.insertCell()
        cell.colSpan = cuts.length
        cell.textContent = 'No code returned'
        continue
      }
      cuts.forEach((c, j) => {
        const score = averages(id, page, j)[metric]
        const cell = r.insertCell()
        if (id === 'random') {
          cell.textContent = pct(score)
          return
        }
        const b = button(cell, pct(score), () => {
          if (page !== null) state.page = page
          state.cut = j
          state.model = id
          $('scope').value = page === null ? 'cut' : 'cell'
          refresh()
          document.querySelector('.demo').scrollIntoView({ block: 'start' })
        })
        b.setAttribute('aria-label', [models[id].name, size(c), pct(score)].join(', '))
        b.style.setProperty('--density', .03 + score * .29)
        if (j === state.cut && state.model === id && (page === null || state.page === page)) b.setAttribute('aria-current', 'true')
      })
    }
    showCuts(firstCut)
  }

  function layouts(page) {
    if (!pages.has(page)) {
      pages.set(page, new Promise((resolve, reject) => {
        const js = document.createElement('script')
        js.src = 'evidence/collection/page-' + page + '.js'
        js.onload = () => resolve(placements[page])
        js.onerror = () => {
          pages.delete(page)
          js.remove()
          reject(new Error('Could not load placements.'))
        }
        document.body.append(js)
      }))
    }
    return pages.get(page)
  }

  async function unpack(encoded) {
    const bytes = Uint8Array.from(atob(encoded), c => c.charCodeAt(0))
    const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('deflate'))
    return new Int16Array(await new Response(stream).arrayBuffer())
  }

  function surface(canvas, w, h) {
    canvas.width = w
    canvas.height = h
    const ctx = canvas.getContext('2d', { alpha: false })
    ctx.fillStyle = 'white'
    ctx.fillRect(0, 0, w, h)
    ctx.imageSmoothingEnabled = false
    return ctx
  }

  function draw(canvas, cut, layout, status) {
    const [w, h] = cut.pixels, [cols, rows] = cut.grid
    const original = $('original')
    const ctx = surface(canvas, w * cols, h * rows)
    ctx.fillStyle = '#b9c6d4'
    ctx.fillRect(0, 0, original.width, original.height)
    if (status !== 'valid') {
      ctx.fillStyle = '#1c3356'
      ctx.textAlign = 'center'
      ctx.font = '122px Georgia'
      ctx.fillText(models[state.model].empty ? 'No code returned' : 'No valid board',
        original.width / 2, original.height / 2)
      return
    }
    if (layout.length !== cols * rows) throw new Error('Placement size mismatch.')
    for (const [k, tile] of layout.entries()) {
      if (!tile) continue
      const i = Math.abs(tile) - 1, x = k % cols * w, y = Math.floor(k / cols) * h
      if (tile < 0) ctx.setTransform(-1, 0, 0, -1, x + w, y + h)
      else ctx.setTransform(1, 0, 0, 1, x, y)
      ctx.drawImage(original, i % cols * w, Math.floor(i / cols) * h, w, h, 0, 0, w, h)
    }
    ctx.resetTransform()
  }

  function inspectEdges(pair, product, paper) {
    const pixels = new Float32Array(Uint8Array.from(atob(pair.pixels), c => c.charCodeAt(0)).buffer)
    const height = product.pixels[1]
    if (pixels.length !== height * 4) throw new Error('Unexpected edge length.')
    let sum = 0
    for (let i = 0; i < pixels.length; i += 4) sum += (pixels[i + 1] - pixels[i + 2]) ** 2
    $('exampleCost').textContent = 'For the first candidate pair on ' + paper.title +
      ' at ' + size(product) + ', the mean squared difference over ' + fmt(height) +
      ' rows is ' + (sum / height).toFixed(6) + '.'
    $('inputDescription').textContent = paper.title + ' · ' + size(product) +
      '. We replayed the first batch of ' + fmt(pair.batch) + ' possible matches. Here’s the very first pair, two columns of pixels from each piece.'
    $('sampleContext').textContent = 'The two middle columns face each other. The outer columns sit one pixel inside each piece. The program still has to decide whether they fit.'
    $('inputMeta').textContent = 'Each array holds ' + fmt(pair.batch) + ' pairs × ' +
      fmt(height) + ' rows × 2 columns. We rounded the 32-bit values here for readability.'
    for (const [side, name] of ['leftEdge', 'rightEdge'].entries()) {
      const ctx = surface($(name), 2, height)
      for (let i = 0; i < height * 2; i++) {
        const shade = Math.round(255 * (1 - pixels[Math.floor(i / 2) * 4 + side * 2 + i % 2]))
        ctx.fillStyle = 'rgb(' + [shade, shade, shade].join(',') + ')'
        ctx.fillRect(i % 2, Math.floor(i / 2), 1, 1)
      }
    }
    const slider = $('line')
    function read() {
      const i = Number(slider.value) - 1
      const y = (i + 0.5) / height * 100
      document.querySelector('.pair').style.setProperty('--position', y + '%')
      $('scanline').textContent = 'Row ' + fmt(i + 1) + ' of ' + fmt(height)
      $('darkness').replaceChildren()
      for (const v of pixels.slice(i * 4, i * 4 + 4)) {
        const tile = document.createElement('span')
        const shade = Math.round(255 * (1 - v))
        tile.style.backgroundColor = 'rgb(' + [shade, shade, shade].join(',') + ')'
        tile.style.color = v > .55 ? 'white' : '#101625'
        tile.textContent = v.toFixed(3)
        $('darkness').append(tile)
      }
    }
    slider.max = height
    slider.value = 1 + Math.floor(pixels.indexOf(Math.max(...pixels)) / 4)
    slider.oninput = read
    read()
  }

  function setMode(mode) {
    state.mode = mode
    for (const b of document.querySelectorAll('[data-mode]')) {
      const active = b.dataset.mode === mode
      b.setAttribute('aria-pressed', active)
      $(b.dataset.mode).hidden = !active
    }
    $('inputView').setAttribute('aria-label', 'Enlarge ' + mode)
  }

  async function render() {
    const serial = ++revision
    const {page, cut, model} = state
    const paper = papers[page], product = cuts[cut], entry = models[model]
    const data = summary[model].cells[page * cuts.length + cut]
    $('paper').textContent = paper.title
    $('paperOptions').querySelectorAll('[role=option]').forEach((option, i) => option.setAttribute('aria-selected', i === page))
    $('artist').value = model
    $('family').hidden = !!entry.control
    if (!entry.control) $('family').src = mark(entry)
    $('cut').value = cut
    $('folio').textContent = (page + 1) + ' / ' + papers.length
    $('pieces').textContent = fmt(count(product)) + ' pieces'
    $('machine').textContent = 'P-' + product.level + ' · ' + product.model + ' · ' + product.sku
    $('number').textContent = product.grid.join(' × ') + ' grid'
    $('credit').textContent = paper.publisher + ' · ' + paper.description
    $('attribution').hidden = paper.slug !== 'quake'
    $('source').href = paper.slug === 'f1099nec' ? 'evidence/commercial/documents/void.pdf' : paper.url + '#page=' + paper.page
    Array.from($('ticks').children).forEach((b, i) => b.setAttribute('aria-pressed', cut === i))
    const [j, n, e, d] = data.example
    const lead = document.createElement('strong')
    lead.textContent = 'First shuffle '
    const result = data.status === 'valid' ? fmt(j) + ' of ' + fmt(n) + ' joins  ·  ' + fmt(e) + ' of ' + fmt(d) + ' exact placements'
      : entry.empty ? 'The model reached the token limit without returning code.' : 'No valid board was returned.'
    $('outcome').replaceChildren(lead, result)
    const [w, h] = product.pixels, [cols, rows] = product.grid
    const reuse = currentSheet?.page === page && currentSheet.cut === cut
    stage.style.setProperty('--sheet', w * cols + ' / ' + h * rows)
    stage.setAttribute('aria-busy', 'true')
    stage.classList.toggle('new-sheet', !reuse)
    stage.classList.remove('unavailable')
    $('notice').hidden = true
    if (!reuse) {
      $('exampleCost').hidden = true
      $('exampleEdges').hidden = true
      $('edgeStatus').textContent = 'Loading edge pixels…'
      $('edgeStatus').hidden = false
    }
    try {
      if (!reuse) {
        const image = new Image()
        image.src = Math.round(product.width * 1000) !== w * 100 ? paper.resampled : paper.file
        const [boards] = await Promise.all([layouts(page), image.decode()])
        const example = boards[cut]
        const received = await unpack(example.random)
        if (serial !== revision) return
        currentSheet = null
        surface($('original'), w * cols, h * rows).drawImage(image, 0, 0)
        draw($('shreds'), product, received, 'valid')
        inspectEdges(example.pair, product, paper)
        currentSheet = {page, cut, example}
      }
      $('exampleCost').hidden = false
      $('edgeStatus').hidden = true
      $('exampleEdges').hidden = false
      const layout = await unpack(currentSheet.example[model])
      if (serial !== revision) return
      draw($('recovered'), product, layout, data.status)
    } catch (error) {
      if (serial !== revision) return
      currentSheet = null
      pages.delete(page)
      stage.classList.add('unavailable')
      $('exampleEdges').hidden = true
      $('exampleCost').hidden = true
      $('edgeStatus').textContent = 'The selected example is unavailable.'
      $('edgeStatus').hidden = false
      $('notice').hidden = false
    } finally {
      if (serial === revision) stage.setAttribute('aria-busy', 'false')
    }
  }

  function saveView() {
    const viewer = {
      paper: papers[state.page].slug,
      cut: cuts[state.cut].sku,
      model: state.model,
      view: state.mode,
      scope: $('scope').value,
      metric: $('metric').value,
      slice: papers[$('slice').value]?.slug
    }
    history.replaceState({viewer}, '')
  }

  function refresh() {
    if (currentSheet?.cut !== state.cut) firstCut = state.cut - state.cut % 2
    const group = groups[$('scope').value]
    if (group && !group(cuts[state.cut])) $('scope').value = 'cut'
    saveView()
    leaderboard()
    matrix()
    render()
  }

  function chooseModel(model) {
    state.model = model
    refresh()
    const bounds = stage.getBoundingClientRect()
    if (bounds.bottom < 180 || bounds.top > innerHeight * 0.55) $('viewer').scrollIntoView()
  }

  function choosePage(page) {
    state.page = (page + papers.length) % papers.length
    if ($('slice').value !== 'all') $('slice').value = state.page
    refresh()
  }

  function route() {
    let params = history.state?.viewer ?? {}
    if (location.hash.startsWith('#paper=')) {
      params = Object.fromEntries(new URLSearchParams(location.hash.slice(1)))
      history.replaceState(null, '', location.href.split('#')[0])
    }
    const page = papers.findIndex(p => p.slug === params.paper)
    const cut = cuts.findIndex(c => c.sku === params.cut)
    const model = params.model
    const slice = papers.findIndex(p => p.slug === params.slice)
    $('slice').value = slice < 0 ? 'all' : slice
    $('metric').value = params.metric === 'exact' ? 'exact' : 'joins'
    const scope = params.scope
    $('scope').value = [...$('scope').options].some(o => o.value === scope) ? scope : 'all'
    setMode(params.view === 'original' ? 'original' : 'shreds')
    state.page = page < 0 ? 0 : page
    state.cut = cut < 0 ? 3 : cut
    const group = groups[$('scope').value]
    if (group && !group(cuts[state.cut])) state.cut = cuts.findIndex(group)
    state.model = model !== 'random' && entries.includes(model) ? model : ranking(null, null).ordered[0]
    refresh()
  }

  function cutPattern(cut) {
    const ns = 'http://www.w3.org/2000/svg'
    const swatch = document.createElementNS(ns, 'svg')
    swatch.setAttribute('aria-hidden', 'true')
    swatch.setAttribute('viewBox', '-9 -12 18 24')
    const grid = document.createElementNS(ns, 'path')
    let path = ''
    for (let x = -(9 - 9 % cut.width); x < 9; x += cut.width) path += 'M' + x + ' -12v24'
    if (cut.pitch) {
      for (let y = -(12 - 12 % cut.pitch); y < 12; y += cut.pitch) path += 'M-9 ' + y + 'h18'
    }
    grid.setAttribute('d', path)
    swatch.append(grid)
    return swatch
  }

  function paperPicker() {
    const trigger = $('paper')
    const menu = $('paperOptions')
    let active = 0, prefix = '', lastKey = 0

    function highlight(index, scroll = true) {
      active = Math.max(0, Math.min(papers.length - 1, index))
      const option = menu.children[active]
      menu.querySelector('.active')?.classList.remove('active')
      option.classList.add('active')
      trigger.setAttribute('aria-activedescendant', option.id)
      if (scroll) option.scrollIntoView({ block: 'nearest' })
    }

    function close() {
      menu.hidden = true
      prefix = ''
      trigger.setAttribute('aria-expanded', 'false')
      trigger.removeAttribute('aria-activedescendant')
    }

    function open() {
      menu.hidden = false
      trigger.focus({ preventScroll: true })
      trigger.setAttribute('aria-expanded', 'true')
      highlight(state.page)
      menu.scrollIntoView({ block: 'nearest' })
    }

    function pick(index) {
      close()
      choosePage(index)
      trigger.focus({ preventScroll: true })
    }

    papers.forEach((paper, i) => {
      const option = document.createElement('div')
      option.setAttribute('role', 'option')
      option.id = 'paper-' + i
      option.textContent = paper.title
      option.onmousemove = () => highlight(i, false)
      option.onclick = () => pick(i)
      menu.append(option)
      $('slice').add(new Option(paper.title, i))
    })
    trigger.onclick = () => menu.hidden ? open() : close()
    trigger.onkeydown = event => {
      if (event.metaKey || event.ctrlKey || event.altKey) return
      const key = event.key
      if (key === 'Tab') return close()
      if (key === 'Escape') return close()
      if (key === ' ' || key === 'Enter') {
        event.preventDefault()
        return menu.hidden ? open() : pick(active)
      }
      const destinations = { ArrowDown: active + 1, ArrowUp: active - 1, Home: 0, End: papers.length - 1 }
      if (!Object.hasOwn(destinations, key) && key.length !== 1) return
      event.preventDefault()
      if (menu.hidden) {
        open()
        if (key === 'ArrowDown' || key === 'ArrowUp') return
      }
      if (Object.hasOwn(destinations, key)) return highlight(destinations[key])
      prefix = (event.timeStamp - lastKey < 700 ? prefix : '') + key.toLowerCase()
      lastKey = event.timeStamp
      const match = papers.findIndex(p => p.title.toLowerCase().startsWith(prefix))
      if (match !== -1) highlight(match)
    }
    document.addEventListener('pointerdown', event => {
      if (!menu.hidden && !trigger.parentNode.contains(event.target)) close()
    })
    trigger.parentNode.addEventListener('focusout', event => {
      if (event.relatedTarget && !trigger.parentNode.contains(event.relatedTarget)) close()
    })
  }

  paperPicker()
  cuts.forEach((c, i) => {
    $('cut').add(new Option(size(c), i))
    const label = c.pitch ? c.width + ' × ' + c.pitch : c.width + ' strip'
    const b = button($('ticks'), label, () => { state.cut = i; refresh() })
    b.prepend(cutPattern(c))
    b.title = size(c) + ' · ' + fmt(count(c)) + ' pieces · 18 × 24 mm detail'
    b.setAttribute('aria-label', size(c) + ', ' + fmt(count(c)) + ' pieces')
  })
  for (const m of [...ranking(null, null).ordered, 'mse']) $('artist').add(new Option(models[m].name, m))
  $('prev').onclick = () => choosePage(state.page - 1)
  $('next').onclick = () => choosePage(state.page + 1)
  $('cut').onchange = e => {
    state.cut = Number(e.target.value)
    refresh()
  }
  $('artist').onchange = e => chooseModel(e.target.value)
  $('retry').onclick = render
  $('scope').onchange = () => {
    const group = groups[$('scope').value]
    if (group && !group(cuts[state.cut])) {
      state.cut = cuts.findIndex(group)
      refresh()
    } else {
      leaderboard()
      saveView()
    }
  }
  $('backCuts').onclick = () => showCuts(firstCut - 2)
  $('moreCuts').onclick = () => showCuts(firstCut + 2)
  compactTable.addEventListener('change', () => showCuts(firstCut))
  $('slice').onchange = $('metric').onchange = () => {
    matrix()
    saveView()
  }
  const complete = participants.filter(m => summary[m].valid === summary[m].cells.length * 3).length
  $('failures').textContent = complete + ' of ' + participants.length + ' models supplied working rules. DeepSeek V4 Pro hit the token cap without returning code. Its one empty answer scored zero on all 240 trials.'
  $('prompt').textContent = study.prompt
  $('baseline').textContent = pct(summary.mse.joins)
  document.querySelectorAll('[data-mode]').forEach(b => {
    b.onclick = () => {
      setMode(b.dataset.mode)
      saveView()
    }
  })
  document.querySelectorAll('a[href="#inputs"], a[href="#details"], .skip').forEach(link => {
    link.onclick = event => {
      event.preventDefault()
      if (link.hash === '#inputs') document.querySelector('.prompt').open = true
      document.querySelector(link.hash).scrollIntoView()
    }
  })
  document.addEventListener('click', event => {
    const link = event.target.closest('a[aria-haspopup="dialog"]')
    if (!link || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return
    event.preventDefault()
    const baseline = link.classList.contains('baseline-link')
    $('accessTitle').textContent = baseline ? 'Pixel difference' : 'OpSec-Bench'
    $('ruleInfo').hidden = !baseline
    $('studyInfo').hidden = baseline
    $('repositoryLink').href = link.href
    $('access').showModal()
  })

  function enlarge() {
    const src = $($('zoomMode').value)
    $('title').textContent = papers[state.page].title + ' · ' + size(cuts[state.cut])
    surface($('large'), src.width, src.height).drawImage(src, 0, 0)
  }

  $('zoomMode').onchange = enlarge
  document.querySelectorAll('.view').forEach(b => {
    b.onclick = () => {
      if (stage.getAttribute('aria-busy') === 'true' || !$('notice').hidden) return
      $('zoomMode').value = b.querySelector('canvas:not([hidden])').id
      $('zoomMode').options[2].text = models[state.model].name
      enlarge()
      $('zoom').showModal()
      $('zoom').scrollTop = $('zoom').scrollLeft = 0
    }
  })
  $('close').onclick = () => $('zoom').close()
  $('pixels').onclick = () => {
    $('pixels').textContent = $('zoom').classList.toggle('native') ? 'Fit width' : 'Actual pixels'
  }
  $('zoom').onclose = () => {
    $('pixels').textContent = 'Actual pixels'
    $('zoom').classList.remove('native')
    $('large').width = $('large').height = 1
  }
  addEventListener('hashchange', () => { if (location.hash.startsWith('#paper=')) route() })
  route()
})()
