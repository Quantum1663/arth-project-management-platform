/** Turn any Axios error into a human-readable message. */
export function getErrorMessage(error, fallback = 'Something went wrong. Please try again.') {
  if (!error?.response) return 'Cannot reach the server. Check your connection.'
  const body = error.response.data
  const details = body?.error?.details
  if (Array.isArray(details) && details.length && body.error.code !== 'VALIDATION_ERROR') {
    return details[0].message ? `${body.error.message}: ${details[0].message}` : body.error.message
  }
  return body?.error?.message || fallback
}

/** Map backend validation details to { fieldName: message } for forms. */
export function getFieldErrors(error) {
  const details = error?.response?.data?.error?.details
  if (!Array.isArray(details)) return {}
  return Object.fromEntries(details.filter((d) => d.field).map((d) => [d.field, d.message]))
}
