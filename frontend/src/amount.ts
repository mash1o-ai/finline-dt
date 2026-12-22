/** Validate grouping before removing separators so a misplaced comma cannot change a payment. */
export function paise(input: string): number {
  const amount = input.trim().replace(/^₹\s*/, '')
  if (!/^(?:\d+|\d{1,3}(,\d{3})+|\d{1,2}(,\d{2})*,\d{3})(\.\d{1,2})?$/.test(amount)) {
    throw new Error('Enter rupees like 12500 or ₹12,500.50. Use up to two decimal places.')
  }
  const [whole, fraction = ''] = amount.replaceAll(',', '').split('.')
  const result = Number(whole) * 100 + Number(fraction.padEnd(2, '0'))
  if (!Number.isSafeInteger(result) || result > 1_000_000_000_000_000) throw new Error('Amount is too large.')
  return result
}

export const optionalPaise = (input:string) => input.trim() ? paise(input) : null
