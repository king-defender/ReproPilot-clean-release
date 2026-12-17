document.querySelector('button').onclick = () => {
  const fields = Array.from(document.querySelectorAll('input'), input =>
    [input.name, input.type === 'checkbox' ? input.checked : input.value])
  document.querySelector('p').textContent = evaluateForm(
    document.title, Object.fromEntries(fields), new URLSearchParams(location.search).has('fixed'))
}
// Dummy state for the local two-page example only.
document.querySelector('button').addEventListener('click', () => {
  const status = document.querySelector('p')
  if (document.title === 'Login') {
    sessionStorage.setItem('demoRole', status.textContent === 'Signed in' ? 'member' : 'guest')
  } else if (new URLSearchParams(location.search).has('journey') &&
             sessionStorage.getItem('demoRole') !== 'member') {
    status.textContent = 'Sign in required'
  }
})
