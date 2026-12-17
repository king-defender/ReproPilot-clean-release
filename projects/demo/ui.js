document.querySelector('button').onclick = () => {
  const fields = Array.from(document.querySelectorAll('input'), input =>
    [input.name, input.type === 'checkbox' ? input.checked : input.value])
  document.querySelector('p').textContent = evaluateForm(
    document.title, Object.fromEntries(fields), location.search === '?fixed')
}
