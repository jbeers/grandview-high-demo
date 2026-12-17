const $ = selector => document.querySelector(selector)
const all = selector => [...document.querySelectorAll(selector)]
const slides = all('section')
let current, state, hint = -1, started
const example = () => state.users[0]
const ssh = () => `ssh -p 2222 ${example()}@${state.host}`
const page = user => `/site/${user}/test.html`

function navigate(index) {
  $('nav').hidden = true
  $('#menu').setAttribute('aria-expanded', 'false')
  if (slides[index]) {
    location.hash = index + 1
    showSlide()
  }
}
function showSlide() {
  const n = Number(location.hash.slice(1)) - 1
  current = slides[n] ? n : 0
  slides.forEach((slide, i) => slide.classList.toggle('active', i === current))
  $('#number').textContent = `${current + 1} / ${slides.length}`
  $('#title').textContent = slides[current].dataset.title
  $('#track div').style.width = `${100 * (current + 1) / slides.length}%`
  $('#back').disabled = current === 0
  $('#next').disabled = current === slides.length - 1
  window.scrollTo(0, 0)
}
slides.forEach((slide, i) => {
  const button = document.createElement('button')
  button.textContent = `${i + 1}. ${slide.dataset.title}`
  button.onclick = () => navigate(i)
  $('nav').append(button)
})
$('#menu').onclick = () => {
  $('nav').hidden = !$('nav').hidden
  $('#menu').setAttribute('aria-expanded', String(!$('nav').hidden))
}
$('#back').onclick = () => navigate(current - 1)
$('#next').onclick = () => navigate(current + 1)
$('#full').onclick = () => document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen()
window.onhashchange = showSlide
window.onkeydown = e => {
  if (e.key === 'Escape') navigate(current)
  if (e.altKey || e.ctrlKey || e.metaKey) return
  if (e.key === 'ArrowRight') navigate(current + 1)
  if (e.key === 'ArrowLeft') navigate(current - 1)
}
showSlide()

function updateHint() {
  if (!state) return
  const hints = [ssh(), 'cd ~  then run:  find . -name WIN_THE_GAME.txt',
    `echo "${example()}" >> PATH   (replace PATH with the find result)`]
  $('#hint').textContent = hints[hint] || 'Hints appear here. Try it from memory first!'
  all('#hints button').forEach((button, i) => {
    button.textContent = `${i <= hint ? 'Show' : 'Reveal'} hint ${i + 1}`
    button.setAttribute('aria-expanded', String(i === hint))
    button.onclick = () => { hint = i === hint ? -1 : i; updateHint() }
  })
}
function draw() {
  const {users, online, published, results, phase} = state
  $('[data-total]').textContent = `${online.length} / ${users.length} connected`
  $('[data-published]').textContent = `${published.length} / ${users.length} published`
  $('#raceTitle').textContent = {practice:'Waiting for the start', ready:'Get ready…', race:'GO! Find the file.'}[phase]
  $('#leader').textContent = results.length ? `First: ${results[0][0]} in ${results[0][1]}s · ${results.length} finished` : 'No finishers yet'
  for (const grid of all('.grid')) {
    const mode = grid.dataset.grid
    const gallery = mode === 'published'
    const cells = users.map(user => {
      const yes = (gallery ? published : online).includes(user)
      const rank = mode === 'race' ? results.findIndex(([name]) => name === user) + 1 : 0
      const cell = document.createElement(gallery && yes ? 'a' : 'span')
      if (gallery && yes) {
        cell.href = page(user)
        cell.target = '_blank'
        cell.rel = 'noopener noreferrer'
      }
      cell.classList.toggle('yes', yes)
      cell.classList.toggle('finished', !!rank)
      cell.textContent = user + (rank ? ` #${rank}` : '')
      const status = gallery ? (yes ? 'published' : 'waiting') : (yes ? 'connected' : 'offline')
      cell.setAttribute('aria-label', `${cell.textContent}, ${status}`)
      return cell
    })
    grid.replaceChildren(...cells)
  }
}
function initialize() {

  const origin = state.origin || 'https://' + state.host
  $('[data-home]').textContent = origin
  $('[data-destination]').textContent = state.host
  $('[data-address-note]').textContent = /^\d+\.\d+\.\d+\.\d+$/.test(state.host)
    ? `We rented this server for a few hours and didn’t give it a name. Type ${origin} to skip step 1.`
    : `Today we use ${state.host}. If you already know a server’s IP address, you can skip the name lookup.`
  $('[data-home]').href = '/'
  $('[data-speaker]').textContent = state.speaker
  all('[data-ssh]').forEach(node => node.textContent = ssh())
  all('[data-example]').forEach(node => node.textContent = example())
  $('[data-page]').href = page(example())
  $('[data-page]').textContent = origin + page(example())
  if (state.preview) rehearsal()
}
function rehearsal() {
  $('aside').hidden = false
  $('#connect').onclick = () => {
    if (state.phase === 'ready') return
    state.online = state.online.includes(example()) ? state.online.filter(u => u !== example()) : [...state.online, example()]
    draw()
  }
  $('#publish').onclick = () => {
    if (!state.published.includes(example())) state.published.push(example())
    draw()
  }
  $('#simulate').onclick = () => {
    if (state.phase === 'ready') {
      state.phase = 'race'
      started = Date.now()
      $('#simulate').textContent = 'Finish seat'
    } else if (state.phase === 'race' && !state.results.some(([u]) => u === example())) {
      if (!state.online.includes(example())) state.online.push(example())
      state.results.push([example(), (Date.now() - started) / 1000])
      $('#simulate').textContent = 'Reset race'
    } else {
      state.phase = 'ready'
      state.online = []; state.results = []; hint = -1; updateHint()
      $('#simulate').textContent = 'Go!'
    }
    draw()
  }
  document.addEventListener('click', e => {
    if (e.target.closest('a[href^="/site/"]')) {
      e.preventDefault()
      alert('Rehearsal only. On the Droplet this opens the student’s saved HTML.')
    }
  })
}
async function poll() {
  try {
    const response = await fetch('/status', {signal: AbortSignal.timeout(4000)})
    if (!response.ok) throw Error('Board unavailable')
    const next = await response.json()
    const previous = state
    state = next
    if (!previous) initialize()
    if (previous?.phase !== state.phase) { hint = -1; updateHint() }
    if (JSON.stringify(state) !== JSON.stringify(previous)) draw()
    $('#feed').textContent = state.preview ? 'Preview' : 'Live'
    $('#feed').className = state.preview ? 'preview' : 'live'
  } catch {
    $('#feed').textContent = 'Offline · retrying'
    $('#feed').className = ''
  }
  if (!state?.preview) setTimeout(poll, 1000)
}
poll()
