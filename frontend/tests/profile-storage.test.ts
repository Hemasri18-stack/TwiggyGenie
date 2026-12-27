import assert from 'node:assert/strict'
import test from 'node:test'
import { DEFAULT_PROFILE, PROFILE_STORAGE_KEY, persistProfile, restaurantParams, restoreProfile } from '../src/profile-storage.ts'
import type { Profile } from '../src/types.ts'

class MemorySession {
  values = new Map<string, string>()
  getItem(key: string) { return this.values.get(key) ?? null }
  setItem(key: string, value: string) { this.values.set(key, value) }
}

const profile: Profile = { diet: 'jain', allergens: ['peanuts'], city: 'Bengaluru', budget: 725 }

test('restores a valid persisted onboarding profile', () => {
  const storage = new MemorySession()
  persistProfile(storage, profile)
  assert.deepEqual(restoreProfile(storage), profile)
})

test('uses safe defaults for malformed or incomplete stored profile data', () => {
  const storage = new MemorySession()
  storage.setItem(PROFILE_STORAGE_KEY, '{invalid')
  assert.deepEqual(restoreProfile(storage), DEFAULT_PROFILE)
  storage.setItem(PROFILE_STORAGE_KEY, JSON.stringify({ city: 'Bengaluru' }))
  assert.deepEqual(restoreProfile(storage), DEFAULT_PROFILE)
  storage.setItem(PROFILE_STORAGE_KEY, JSON.stringify({ ...profile, budget: -5 }))
  assert.deepEqual(restoreProfile(storage), DEFAULT_PROFILE)
})

test('uses defaults when no stored profile exists', () => {
  assert.deepEqual(restoreProfile(new MemorySession()), DEFAULT_PROFILE)
})

test('restored city and budget are used for discovery after refresh', () => {
  const storage = new MemorySession()
  persistProfile(storage, profile)
  const restored = restoreProfile(storage)
  const params = restaurantParams(restored)
  assert.equal(params.get('city'), 'Bengaluru')
  assert.equal(params.get('budget'), '725')
})
