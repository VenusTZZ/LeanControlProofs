async function copyText(button, text) {
  const label = button.querySelector('span')
  try {
    await navigator.clipboard.writeText(text)
    label.dataset.original ??= label.textContent
    label.textContent = '已复制'
    setTimeout(() => { label.textContent = label.dataset.original }, 2300)
  } catch {
    window.prompt('请手动复制', text)
  }
}

for (const button of document.querySelectorAll('[data-copy]')) {
  button.onclick = () => copyText(button, button.dataset.copy.replace('{origin}', location.origin))
}

if (document.querySelector('#tasks')) {
  const input = document.querySelector('#filter')
  const area = document.querySelector('#area')
  const rows = document.querySelectorAll('.row')
  function filter() {
    let count = 0
    const query = input.value.trim().toLowerCase()
    for (const row of rows) {
      row.hidden = (area.value && area.value !== row.dataset.area) ||
        !row.querySelector('.task').textContent.toLowerCase().includes(query)
      if (!row.hidden) count++
    }
    document.querySelector('#empty').hidden = count !== 0
    document.querySelector('#total').textContent = count
  }
  input.oninput = area.onchange = filter
  document.querySelector('#reset').onclick = () => {
    input.value = area.value = ''
    filter()
    input.focus()
  }
  window.addEventListener('pageshow', filter)
}
