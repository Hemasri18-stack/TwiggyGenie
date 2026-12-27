import type { Profile } from './types'

export const PROFILE_STORAGE_KEY = 'twiggy-profile'
export const DEFAULT_PROFILE: Profile = { diet: 'veg', allergens: [], city: '', budget: 500 }

type SessionStore = Pick<Storage, 'getItem' | 'setItem'>
const diets = new Set<Profile['diet']>(['veg', 'jain', 'eggetarian', 'nonveg'])

export function restoreProfile(storage: SessionStore): Profile {
  try {
    const raw = storage.getItem(PROFILE_STORAGE_KEY)
    if (!raw) return { ...DEFAULT_PROFILE, allergens: [] }
    const value: unknown = JSON.parse(raw)
    if (!value || typeof value !== 'object') return { ...DEFAULT_PROFILE, allergens: [] }
    const candidate = value as Record<string, unknown>
    if (!diets.has(candidate.diet as Profile['diet']) || typeof candidate.city !== 'string' ||
        typeof candidate.budget !== 'number' || !Number.isInteger(candidate.budget) ||
        candidate.budget < 0 || candidate.budget > 100000 || !Array.isArray(candidate.allergens) ||
        !candidate.allergens.every(item => typeof item === 'string')) {
      return { ...DEFAULT_PROFILE, allergens: [] }
    }
    return {
      diet: candidate.diet as Profile['diet'],
      allergens: candidate.allergens as string[],
      city: candidate.city,
      budget: candidate.budget,
    }
  } catch {
    return { ...DEFAULT_PROFILE, allergens: [] }
  }
}

export function persistProfile(storage: SessionStore, profile: Profile): void {
  storage.setItem(PROFILE_STORAGE_KEY, JSON.stringify(profile))
}

export function restaurantParams(profile: Profile, search = ''): URLSearchParams {
  const params = new URLSearchParams({ limit: '50', sort_by: 'rating', descending: 'true' })
  if (search.trim()) params.set('q', search.trim())
  if (profile.city.trim()) params.set('city', profile.city.trim())
  if (profile.budget) params.set('budget', String(profile.budget))
  return params
}
