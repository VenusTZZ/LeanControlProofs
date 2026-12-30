for (const button of document.querySelectorAll('[data-copy]')) {
  button.addEventListener('click', async () => {
    const text = button.dataset.copy.replace('{origin}', location.origin)
    try {
      await navigator.clipboard.writeText(text)
      const label = button.querySelector('span')
      label.textContent = '提示词已复制'
      setTimeout(() => { label.textContent = '复制 Agent 提示词' }, 2400)
    } catch {
      window.prompt('请手动复制这段提示词', text)
    }
  })
}
