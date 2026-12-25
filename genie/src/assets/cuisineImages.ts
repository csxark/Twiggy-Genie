import heroDining from './hero-dining.jpg'
import cuisineSouth from './cuisine-south.jpg'
import cuisineNorth from './cuisine-north.jpg'
import cuisineTable from './cuisine-table.jpg'
import cuisineBiryani from './cuisine-biryani.jpg'
import cuisineHealthy from './cuisine-healthy.jpg'

export { heroDining, cuisineSouth, cuisineNorth, cuisineTable, cuisineBiryani, cuisineHealthy }

/**
 * Maps a restaurant or dish cuisine string to a cohesive local editorial
 * photograph. Used purely as ambience art when the backend catalogue does not
 * carry per-restaurant photography.
 */
export function cuisineImage(cuisine?: string | null, seed?: string): string {
  const key = (cuisine ?? '').toLowerCase()
  if (key.includes('south') || key.includes('dosa') || key.includes('idli') || key.includes('udupi')) {
    return cuisineSouth
  }
  if (key.includes('biryani') || key.includes('hyderabadi') || key.includes('rice') || key.includes('pulao') || key.includes('mughlai')) {
    return cuisineBiryani
  }
  if (key.includes('chinese') || key.includes('asian') || key.includes('noodle') || key.includes('momo') || key.includes('thai')) {
    return cuisineTable
  }
  if (key.includes('healthy') || key.includes('salad') || key.includes('bowl') || key.includes('jain') || key.includes('vegan')) {
    return cuisineHealthy
  }
  if (key.includes('north') || key.includes('punjabi') || key.includes('curry') || key.includes('tandoor') || key.includes('paneer')) {
    return cuisineNorth
  }
  const pool = [cuisineNorth, cuisineSouth, cuisineBiryani, cuisineHealthy, cuisineTable]
  if (!seed) return heroDining
  let hash = 0
  for (let i = 0; i < seed.length; i += 1) hash = (hash * 31 + seed.charCodeAt(i)) >>> 0
  return pool[hash % pool.length]
}
