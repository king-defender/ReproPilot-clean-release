// Synthetic UI decisions only. No authentication or transactions.
function evaluateForm(moduleName, f, fixed) {
  if (moduleName === 'Login') {
    if (f.Suspended) return 'Account unavailable'
    if (!f.Email.trim()) return 'Email required'
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(f.Email)) return 'Enter a valid email'
    if (f.Code.length < 4 || f.Code.length > 6) return 'Invalid length'
    return 'Signed in'
  }
  if (moduleName !== 'Checkout') throw new Error('Unknown demo module')
  if (!Number.isFinite(Number(f.Quantity))) return 'Enter a number'
  // Deliberate off-by-one regression in the broken control.
  if (+f.Quantity < 1 || +f.Quantity > (fixed ? 10 : 9)) return 'Quantity out of range'
  if (f.Delivery && !f.Address.trim()) return 'Address required'
  return 'Order ready'
}
if (typeof module !== 'undefined') module.exports = evaluateForm
