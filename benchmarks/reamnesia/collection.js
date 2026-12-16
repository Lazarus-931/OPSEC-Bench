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
  const state = { page: 0, cut: 3, model: null }
  const pages = new Map()
  const stage = document.querySelector('.stage')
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

  function averages(model, page, cut) {
    const values = summary[model].cells.filter((_, i) =>
      (page === null || Math.floor(i / cuts.length) === page) &&
      (cut === null || i % cuts.length === cut))
    const sum = field => values.reduce((n, x) => n + x[field], 0)
    return { joins: sum('joins') / values.length, exact: sum('exact') / values.length,
      valid: sum('valid'), trials: values.length * 3 }
  }

  function ranking(page, cut, metric = 'joins') {
    const results = Object.fromEntries(entries.map(m => [m, averages(m, page, cut)]))
    const ordered = [...participants].sort((a, b) => results[b][metric] - results[a][metric])
    return { results, ordered }
  }

  function leaderboard() {
    const scope = $('scope').value
    const page = ['page', 'cell'].includes(scope) ? state.page : null
    const cut = ['cut', 'cell'].includes(scope) ? state.cut : null
    const { results, ordered } = ranking(page, cut)
    const total = results.mse.trials
    const subject = [page === null ? 'All papers' : papers[page].title, cut === null ? 'all cuts' : size(cuts[cut])]
    $('basis').textContent = subject.join(' · ') + ' · ' + total + ' trials per rule'
    const delta = 100 * (results[state.model].joins - results.mse.joins)
    const margin = Math.abs(delta) < .005 ? 'within 0.005' : Math.abs(delta).toFixed(2)
    const direction = Math.abs(delta) < .005 ? 'of' : delta > 0 ? 'above' : 'below'
    $('difference').textContent = state.model === 'mse' ? 'The control uses the same assembler with a fixed pixel rule.'
      : models[state.model].empty ? 'No visible code. One empty response accounts for all failed runs.'
      : models[state.model].name + ' is ' + margin + ' percentage points ' + direction + ' the pixel control on joins.'
    const [list, base] = $('scores').tBodies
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
        b.setAttribute('aria-pressed', state.model === id)
        row.classList.toggle('selected', state.model === id)
        row.onclick = event => { if (event.target !== b) select() }
      } else {
        row.className = 'static'
      }
      if (model.empty) row.classList.add('muted')
      const recall = row.insertCell()
      recall.textContent = model.empty ? 'No code' : pct(value.joins)
      recall.title = (value.joins * 100).toFixed(5) + '%'
      row.insertCell().textContent = model.empty ? '—' : pct(value.exact)
      row.insertCell().textContent = value.valid + '/' + total
    }
  }

  function matrix() {
    const table = $('matrix')
    table.replaceChildren()
    const metric = $('metric').value
    const page = $('slice').value === 'all' ? null : Number($('slice').value)
    const { ordered } = ranking(page, null, metric)
    $('matrixNote').textContent = (page === null ? 30 : 3) + ' trials per cell. Select a score to inspect its first example.'
    const row = table.createTHead().insertRow()
    header(row, 'Cut in mm')
    for (const cut of cuts) header(row, size(cut).replace(' mm', ''))
    const body = table.createTBody()
    for (const id of [...ordered, ...controls]) {
      const r = body.insertRow()
      header(r, models[id].name)
      if (models[id].empty) {
        const cell = r.insertCell()
        cell.colSpan = cuts.length
        cell.textContent = 'No visible code within the token budget'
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
        if (j === state.cut && state.model === id) b.setAttribute('aria-current', 'true')
      })
    }
  }

  function layouts(page) {
    if (!pages.has(page)) {
      pages.set(page, new Promise((resolve, reject) => {
        const js = document.createElement('script')
        js.src = 'evidence/collection/page-' + page + '.js'
        js.onload = () => resolve(placements[page])
        js.onerror = () => reject(new Error('Missing local placement data.'))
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

  function draw(image, cut, layout, status) {
    const [w, h] = cut.pixels, [cols, rows] = cut.grid
    const original = $('original')
    surface(original, w * cols, h * rows).drawImage(image, 0, 0)
    const ctx = surface($('recovered'), original.width, original.height)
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

  async function render() {
    const serial = ++revision
    const {page, cut, model} = state
    const paper = papers[page], product = cuts[cut], entry = models[model]
    const data = summary[model].cells[page * cuts.length + cut]
    $('paper').value = page
    $('artist').value = model
    $('cut').value = cut
    $('folio').textContent = (page + 1) + ' / ' + papers.length
    $('pieces').textContent = fmt(count(product)) + ' pieces'
    $('machine').textContent = product.model + ' · ' + product.sku
    $('number').textContent = product.grid.join(' × ') + ' grid'
    $('credit').textContent = paper.publisher + ' · ' + paper.description
    $('attribution').hidden = paper.slug !== 'quake'
    $('source').href = paper.slug === 'f1099nec' ? 'evidence/commercial/documents/void.pdf' : paper.url + '#page=' + paper.page
    $('receipt').hidden = !!entry.control
    $('receipt').href = entry.control ? 'evidence/edge/control.py' : entry.path + '/receipt.json'
    $('response').href = entry.control ? 'evidence/edge/control.py' : entry.path + '/response.txt'
    $('response').textContent = entry.control ? 'Control rule' : 'Model response'
    $('permalink').href = location.href
    $('permalink').textContent = 'Copy link'
    Array.from($('ticks').children).forEach((b, i) => b.setAttribute('aria-pressed', cut === i))
    const [j, n, e, d] = data.example
    const lead = document.createElement('strong')
    lead.textContent = 'First example · '
    const result = data.status === 'valid' ? fmt(j) + ' of ' + fmt(n) + ' joins, ' + fmt(e) + ' of ' + fmt(d) + ' exact placements.'
      : entry.empty ? 'The response ended at the token limit with no visible code.' : 'No valid board was returned.'
    $('outcome').replaceChildren(lead, result)
    stage.setAttribute('aria-busy', 'true')
    $('notice').hidden = true
    try {
      const image = new Image()
      image.src = Math.round(product.width * 1000) !== product.pixels[0] * 100 ? paper.resampled : paper.file
      const [boards] = await Promise.all([layouts(page), image.decode()])
      const layout = await unpack(boards[cut][model])
      if (serial !== revision) return
      draw(image, product, layout, data.status)
      stage.setAttribute('aria-busy', 'false')
    } catch (error) {
      if (serial !== revision) return
      $('notice').textContent = 'Unable to load this example. ' + error.message
      $('notice').hidden = false
    }
  }

  function refresh() {
    const query = new URLSearchParams({ paper: papers[state.page].slug, cut: cuts[state.cut].sku, model: state.model })
    history.replaceState(null, '', '#' + query)
    leaderboard()
    matrix()
    render()
  }

  function chooseModel(model) {
    state.model = model
    refresh()
    if (stage.getBoundingClientRect().bottom < 180) document.querySelector('.demo').scrollIntoView()
  }

  function choosePage(page) {
    state.page = (page + papers.length) % papers.length
    if ($('slice').value !== 'all') $('slice').value = state.page
    refresh()
  }

  function route() {
    const params = new URLSearchParams(location.hash.slice(1))
    const page = papers.findIndex(p => p.slug === params.get('paper'))
    const cut = cuts.findIndex(c => c.sku === params.get('cut'))
    const model = params.get('model')
    state.page = page < 0 ? 0 : page
    state.cut = cut < 0 ? 3 : cut
    state.model = model !== 'random' && entries.includes(model) ? model : ranking(null, null).ordered[0]
    refresh()
  }

  papers.forEach((p, i) => {
    $('paper').add(new Option(p.title, i))
    $('slice').add(new Option(p.title, i))
  })
  cuts.forEach((c, i) => {
    $('cut').add(new Option(size(c), i))
    const b = button($('ticks'), fmt(count(c)), () => { state.cut = i; refresh() })
    b.title = size(c)
    b.setAttribute('aria-label', size(c) + ', ' + fmt(count(c)) + ' pieces')
  })
  for (const m of [...ranking(null, null).ordered, 'mse']) $('artist').add(new Option(models[m].name, m))
  $('prev').onclick = () => choosePage(state.page - 1)
  $('next').onclick = () => choosePage(state.page + 1)
  $('paper').onchange = e => choosePage(Number(e.target.value))
  $('cut').onchange = e => { state.cut = Number(e.target.value); refresh() }
  $('artist').onchange = e => chooseModel(e.target.value)
  $('scope').onchange = leaderboard
  $('slice').onchange = matrix
  $('metric').onchange = matrix
  document.querySelectorAll('nav a[href^="#"]').forEach(link => {
    link.onclick = event => {
      event.preventDefault()
      const section = document.querySelector(link.hash)
      section.querySelector('details').open = true
      section.scrollIntoView()
    }
  })
  document.querySelectorAll('.view').forEach(b => {
    b.onclick = () => {
      const src = b.querySelector('canvas')
      $('title').textContent = papers[state.page].title + ' · ' + (src.id === 'original' ? 'Original' : models[state.model].name)
      surface($('large'), src.width, src.height).drawImage(src, 0, 0)
      $('zoom').showModal()
      $('zoom').scrollTop = $('zoom').scrollLeft = 0
    }
  })
  $('permalink').onclick = async event => {
    event.preventDefault()
    const link = $('permalink')
    try {
      await navigator.clipboard.writeText(link.href)
      link.textContent = 'Copied'
    } catch {
      link.textContent = 'Right-click to copy link'
    }
  }
  $('close').onclick = () => $('zoom').close()
  $('pixels').onclick = () => {
    $('pixels').textContent = $('zoom').classList.toggle('native') ? 'Fit width' : 'Actual pixels'
  }
  $('zoom').onclose = () => {
    $('pixels').textContent = 'Actual pixels'
    $('zoom').classList.remove('native')
  }
  addEventListener('hashchange', () => { if (location.hash.startsWith('#paper=')) route() })
  route()
})()
