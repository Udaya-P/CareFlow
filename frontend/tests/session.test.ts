import assert from 'node:assert/strict'
import { test } from 'node:test'
import { AxiosError, type AxiosAdapter } from 'axios'

// Older Node versions have no sessionStorage.
const stored = new Map<string, string>()
Object.defineProperty(globalThis, 'sessionStorage', {
  value: {
    getItem: (key: string) => stored.get(key) ?? null,
    setItem: (key: string, value: string) => stored.set(key, value),
    removeItem: (key: string) => stored.delete(key),
  },
})

const { default: apiClient } = await import('../src/services/apiClient.ts')
const session = await import('../src/services/session.ts')

test('simultaneous 401s share one refresh, and a refused refresh ends the session', async () => {
  let validAccess = 'access-2'
  let validRefresh = 'refresh-1'
  let refreshCount = 0
  let expiredCount = 0
  const requestCounts: Record<string, number> = {}
  session.setSessionExpiredHandler(() => expiredCount++)

  // Stands in for the backend, which accepts each refresh token only once.
  const server: AxiosAdapter = async (config) => {
    await new Promise((resolve) => setTimeout(resolve, 5))
    const reply = (status: number, data: unknown) => {
      const response = { status, data, statusText: '', headers: {}, config }
      if (status >= 400) throw new AxiosError('', '', config, null, response)
      return response
    }
    if (config.url === '/auth/token/refresh/') {
      refreshCount++
      if (JSON.parse(config.data).refresh !== validRefresh) return reply(401, {})
      validRefresh = 'refresh-2'
      return reply(200, { access: 'access-2', refresh: 'refresh-2' })
    }
    requestCounts[config.url!] = (requestCounts[config.url!] ?? 0) + 1
    const isValid = config.headers.Authorization === `Bearer ${validAccess}`
    return reply(isValid ? 200 : 401, { url: config.url })
  }
  apiClient.defaults.adapter = server

  session.startSession({ access: 'access-1', refresh: 'refresh-1' })
  const urls = ['/a/', '/b/', '/c/', '/d/', '/e/']
  const responses = await Promise.all(urls.map((url) => apiClient.get(url)))

  assert.deepEqual(responses.map(({ data }) => data.url), urls)
  assert.equal(refreshCount, 1)
  assert.equal(session.getRefreshToken(), 'refresh-2')
  assert.equal(session.getAccessToken(), 'access-2')
  assert.deepEqual(Object.values(requestCounts), [2, 2, 2, 2, 2])

  // Now neither token is accepted any more.
  validAccess = 'none'
  validRefresh = 'none'
  const results = await Promise.allSettled(urls.map((url) => apiClient.get(url)))

  assert.ok(results.every(({ status }) => status === 'rejected'))
  assert.equal(refreshCount, 2)
  assert.equal(expiredCount, 1)
  assert.equal(session.getAccessToken(), null)
  assert.equal(session.getRefreshToken(), null)
})
