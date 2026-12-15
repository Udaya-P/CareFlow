import assert from 'node:assert/strict'
import { test } from 'node:test'
import { decideAccess, homePaths, pathAfterLogin } from '../src/routes/access.ts'
import type { Role } from '../src/types/api.ts'

test('each role reaches only its own pages', () => {
  const roles = Object.keys(homePaths) as Role[]
  for (const role of roles) {
    for (const page of roles) {
      const expected = role === page ? 'allow' : 'unauthorized'
      assert.equal(decideAccess('authenticated', role, page), expected)
    }
    assert.equal(decideAccess('anonymous', undefined, role), 'login')
    // Nothing protected may appear while the session is still being checked.
    assert.equal(decideAccess('loading', undefined, role), 'wait')
  }

  assert.equal(pathAfterLogin('PATIENT', '/patient/records'), '/patient/records')
  for (const requested of ['/doctor/queue', '/patients', 'https://example.com', null]) {
    assert.equal(pathAfterLogin('PATIENT', requested), '/patient')
  }
})
